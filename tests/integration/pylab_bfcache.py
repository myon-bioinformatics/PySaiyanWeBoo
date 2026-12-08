"""Real BFCache probes for PSWB pylab, using Chromium's CDP lifecycle directly.

Run with the same Python environment as tests/integration/pages_browser.py:
    uv run --locked --group gradio python tests/integration/pylab_bfcache.py

The default browser is Playwright's full Chromium (channel="chromium"). A shell
can be supplied with --chrome for diagnostics, but a missed BFCache is a failure,
never a skip or a successful reload. No Page.go_back/locator lifecycle is used.
"""

import argparse
import contextlib
import functools
import http.server
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone

from playwright.sync_api import Error as PlaywrightError, sync_playwright


RUNTIME = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/"

# Appended to the existing integration fixture only. The first tick stays quick;
# the second executes real synchronous Python until pagehide terminates its
# Worker. A third tick queued in the UI must never be posted after restoration.
HOLD_SECOND_TICK = '''
import time as _bf_time
_bf_tick = tick
def tick(amount=1):
    if ticks == 1:
        until = _bf_time.monotonic() + 30
        while _bf_time.monotonic() < until:
            pass
    return _bf_tick(amount)
'''

# Subclass the native Worker only to count real lifecycle operations. No Worker,
# Python operation, reply, Plotly renderer or page transition is simulated.
# The log stores primitive values, not Worker references or remote object handles.
OBSERVE = r"""(() => {
  const log = globalThis.__bfprobe = {token: crypto.randomUUID(), events: [], workers: [], errors: []};
  for (const type of ['pageshow', 'pagehide']) addEventListener(type, e =>
    log.events.push({type, persisted: e.persisted}));
  addEventListener('error', e => log.errors.push(String(e.message)));
  addEventListener('unhandledrejection', e => log.errors.push(String(e.reason)));
  const NativeWorker = globalThis.Worker;
  globalThis.Worker = class extends NativeWorker {
    constructor(...args) {
      super(...args);
      this.probeRecord = {commands: [], replies: [], terminated: 0};
      log.workers.push(this.probeRecord);
      this.addEventListener('message', ({data}) => {
        if (!Array.isArray(data)) return;
        this.probeRecord.replies.push({id: data[0], error: data[1], python: data[2]?.python});
      });
    }
    postMessage(data, ...rest) {
      if (Array.isArray(data)) this.probeRecord.commands.push({id: data[0], name: data[1]});
      return super.postMessage(data, ...rest);
    }
    terminate() { this.probeRecord.terminated++; return super.terminate(); }
  };
})();"""

SNAPSHOT = r"""(() => {
  const root = document.querySelector('[data-ui-pylab]');
  const el = name => root?.querySelector('[data-pylab-' + name + ']');
  return {url: location.href, documentReady: document.readyState, ...globalThis.__bfprobe,
    ready: root?.hasAttribute('data-pylab-ready'), busy: root?.getAttribute('aria-busy'),
    status: el('status')?.textContent, definition: el('text')?.value,
    stepDisabled: el('step')?.disabled, runDisabled: el('run')?.disabled,
    runText: el('run')?.textContent, applyDisabled: el('load')?.disabled,
    plotY: el('figures')?.firstElementChild?.data?.[0]?.y,
    plotPoints: el('figures')?.querySelectorAll('.point').length,
    plotlyGlobal: typeof globalThis.Plotly};
})()"""


class FixtureServer(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, root, gate=False):
        self.requests = {}
        self.gate = gate
        self.started = threading.Event()
        self.release = threading.Event()
        super().__init__(("127.0.0.1", 0), functools.partial(Handler, directory=str(root)))
        self.thread = threading.Thread(target=self.serve_forever, daemon=True)
        self.thread.start()
        self.origin = f"http://127.0.0.1:{self.server_port}"

    def close(self):
        self.release.set()
        self.shutdown()
        self.server_close()


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        name = self.path.split("?")[0]
        count = self.server.requests[name] = self.server.requests.get(name, 0) + 1
        if name == "/python.json" and count == 1 and self.server.gate:
            # Hold only the first sources response. Real Pyodide has already
            # initialized before PYTHON_ROOM asks for it. Its Worker is still
            # booting, and a real pagehide must terminate it.
            self.server.started.set()
            self.server.release.wait(90)
        try:
            super().do_GET()
        except (BrokenPipeError, ConnectionResetError):
            pass  # Terminating the old Worker cancels this held fetch.


@contextlib.contextmanager
def fixture(ui, *, lab_source=None, gate=False, mirror=None):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        if lab_source is not None:
            from pages_browser import PylabRecoveryBrowserTests

            if mirror:
                (root / "assets").symlink_to(Path(mirror).resolve(), target_is_directory=True)
            document = ui.component_document(
                "pylab", sources="python.json", module="lab", pyodide=RUNTIME,
                renderer="./plotly.min.mjs", renderer_options=PylabRecoveryBrowserTests.RENDERER_OPTIONS,
                presets=[{"label": "BFCache", "text": "original"}],
            )
            (root / "plotly.min.mjs").write_bytes(PylabRecoveryBrowserTests.RENDERER.read_bytes())
            if mirror:
                # The public generator validates HTTPS CDN URLs. Only this
                # local fixture repoints those same real assets to its server,
                # avoiding DevTools request interception during navigation.
                document = document.replace(RUNTIME, "./assets/pyodide/")
            (root / "lab.html").write_text(document, encoding="utf-8")
            (root / "python.json").write_text(json.dumps({"lab.py": lab_source}), encoding="utf-8")
        else:
            (root / "minimal.html").write_text("<!doctype html><title>BFCache probe</title><p>BFCache</p>", encoding="utf-8")
        (root / "away.html").write_text("<!doctype html><title>Away</title><p>Away</p>", encoding="utf-8")
        server = FixtureServer(root, gate)
        try:
            yield server
        finally:
            server.close()


class Probe:
    def __init__(self, browser):
        self.context = browser.new_context()
        self.page = self.context.new_page()
        self.cdp = self.context.new_cdp_session(self.page)
        self.misses = []
        self.cdp.on("Page.backForwardCacheNotUsed", lambda event: self.misses.append(event))
        self.cdp.send("Page.enable")
        self.cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": OBSERVE})

    def close(self):
        self.context.close()

    def evaluate(self, expression):
        response = self.cdp.send("Runtime.evaluate", {"expression": expression, "returnByValue": True})
        if "exceptionDetails" in response:
            raise AssertionError(response["exceptionDetails"])
        return response["result"].get("value")

    def wait(self, expression, *, timeout=60):
        deadline = time.monotonic() + timeout
        last = None
        while time.monotonic() < deadline:
            try:
                last = self.evaluate(expression)
                if last:
                    return last
            except PlaywrightError as error:
                # The old default execution context disappears during a real
                # document transition. Ask again once the next one is current.
                last = str(error)
            time.sleep(0.04)
        raise AssertionError(f"Timed out: {expression}\nlast={last}\nBFCache misses={self.misses}")

    def snapshot(self):
        return self.evaluate(SNAPSHOT)

    def navigate(self, url):
        response = self.cdp.send("Page.navigate", {"url": url})
        assert not response.get("errorText"), response
        self.wait(f"location.href === {json.dumps(url)} && !!globalThis.__bfprobe && "
                  "__bfprobe.events.some(e => e.type === 'pageshow')")

    def roundtrip(self, server, path, before):
        navigation = self.cdp.send("Page.getNavigationHistory")
        entry = navigation["entries"][navigation["currentIndex"]]
        self.navigate(server.origin + "/away.html")
        # The old fetch is allowed to finish only after navigation closed the
        # old Worker. It must not become a valid response in the restored lab.
        server.release.set()
        self.cdp.send("Page.navigateToHistoryEntry", {"entryId": entry["id"]})
        self.wait(f"location.href === {json.dumps(server.origin + path)} && "
                  "globalThis.__bfprobe?.events.some(e => e.type === 'pageshow') && "
                  f"(__bfprobe.token !== {json.dumps(before['token'])} || "
                  "__bfprobe.events.filter(e => e.type === 'pageshow').length === 2)")
        after = self.snapshot()
        assert after["token"] == before["token"], {"error": "Document was replaced", "before": before, "after": after, "misses": self.misses}
        assert {"type": "pagehide", "persisted": True} in after["events"], after
        assert {"type": "pageshow", "persisted": True} in after["events"], {"after": after, "misses": self.misses}
        assert server.requests.get(path) == 1, server.requests
        return after

    def click(self, name):
        self.evaluate(f"document.querySelector('[data-pylab-{name}]').click()")


def minimal(browser, ui, evidence):
    with fixture(ui) as server:
        probe = Probe(browser)
        try:
            probe.navigate(server.origin + "/minimal.html")
            before = probe.snapshot()
            evidence["before"] = before
            after = probe.roundtrip(server, "/minimal.html", before)
            evidence.update(after=after, requests=dict(server.requests), misses=probe.misses)
        finally:
            evidence["misses"] = probe.misses
            evidence["requests"] = dict(server.requests)
            try:
                evidence["last"] = probe.snapshot()
            except Exception as error:
                evidence["last_error"] = str(error)
            probe.close()


def pylab(browser, ui, evidence, *, lab_source, gate=False, mirror=None):
    if not gate:
        lab_source += HOLD_SECOND_TICK
    with fixture(ui, lab_source=lab_source, gate=gate, mirror=mirror) as server:
        probe = Probe(browser)
        try:
            probe.navigate(server.origin + "/lab.html")
            if gate:
                assert server.started.wait(60), "The real Pyodide Worker never requested its sources"
                before = probe.snapshot()
                assert before["busy"] == "true" and not before["ready"], before
                assert [x["name"] for x in before["workers"][0]["commands"]] == ["boot"], before
            else:
                probe.wait("document.querySelector('[data-ui-pylab]')?.hasAttribute('data-pylab-ready')")
                probe.click("step")
                probe.wait("document.querySelector('[data-pylab-status]')?.textContent === 'tick 1: original'")
                # Both actions enter pylab's real queue. The first gets posted
                # to the old Worker and is held inside Python; the second is
                # still queued when real pagehide invalidates the generation.
                probe.evaluate("document.querySelector('[data-pylab-step]').click(); "
                               "document.querySelector('[data-pylab-step]').click()")
                probe.wait("__bfprobe.workers[0].commands.length === 4")
            probe.evaluate("document.querySelector('[data-pylab-text]').value = 'retained definition'")
            before = probe.snapshot()
            evidence["before"] = before
            assert len(before["workers"]) == 1, before
            assert before["busy"] == "true", before
            if not gate:
                assert [x["name"] for x in before["workers"][0]["commands"]] == ["boot", "load", "tick", "tick"], before
                assert len(before["workers"][0]["replies"]) == 3, before
                assert before["status"] == "tick 1: original", before
            after = probe.roundtrip(server, "/lab.html", before)
            probe.wait("document.querySelector('[data-ui-pylab]')?.getAttribute('aria-busy') === 'false'")
            after = probe.snapshot()
            evidence["restored"] = after
            assert not after["ready"] and after["stepDisabled"] and after["runDisabled"], after
            assert after["definition"] == "retained definition", after
            assert "「適用」" in after["status"], after
            assert len(after["workers"]) == 1 and after["workers"][0]["terminated"] == 1, after
            assert after["workers"][0]["commands"] == before["workers"][0]["commands"], after
            assert after["workers"][0]["replies"] == before["workers"][0]["replies"], after
            # The native disabled button and generation guard must both keep
            # stale actions from implicitly booting the replacement Worker.
            probe.click("step")
            time.sleep(0.20)
            stopped = probe.snapshot()
            assert stopped["workers"] == after["workers"] and not stopped["ready"], stopped
            probe.click("load")
            probe.wait("document.querySelector('[data-ui-pylab]')?.hasAttribute('data-pylab-ready')")
            probe.wait("document.querySelector('[data-ui-pylab]')?.getAttribute('aria-busy') === 'false'")
            applied = probe.snapshot()
            assert applied["status"] == "tick 0: retained definition" and applied["plotY"] == [0], applied
            assert len(applied["workers"]) == 2 and applied["workers"][1]["terminated"] == 0, applied
            assert [x["name"] for x in applied["workers"][1]["commands"]] == ["boot", "load"], applied
            probe.click("step")
            probe.wait("document.querySelector('[data-pylab-status]')?.textContent === 'tick 1: retained definition'")
            probe.wait("document.querySelector('[data-pylab-figures] > div')?.data?.[0]?.y?.[0] === 1")
            probe.wait("document.querySelector('[data-ui-pylab]')?.getAttribute('aria-busy') === 'false'")
            final = probe.snapshot()
            assert final["plotPoints"] == 1 and final["plotY"] == [1], final
            assert [x["name"] for x in final["workers"][1]["commands"]] == ["boot", "load", "tick"], final
            assert final["workers"][0] == after["workers"][0], final
            assert final["errors"] == [], final
            assert server.requests.get("/lab.html") == 1 and server.requests.get("/python.json") == 2, server.requests
            evidence.update(applied=applied, final=final, requests=dict(server.requests), misses=probe.misses)
        finally:
            evidence["misses"] = probe.misses
            evidence["requests"] = dict(server.requests)
            try:
                evidence["last"] = probe.snapshot()
            except Exception as error:
                evidence["last_error"] = str(error)
            probe.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--chrome", default=os.environ.get("PSWB_BFCACHE_CHROME"))
    parser.add_argument("--mirror", default=os.environ.get("CHAT_MIRROR"))
    parser.add_argument("--output", type=Path, default=Path("build/gradio-dom/pylab/bfcache.json"))
    parser.add_argument("--minimal-only", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo.resolve()))
    sys.path.insert(0, str(args.repo.resolve() / "tests/integration"))
    import pysaiyanweboo as ui
    from pages_browser import PylabRecoveryBrowserTests

    evidence = {"browser": {}, "cases": [], "at": datetime.now(timezone.utc).isoformat(),
                "commit": subprocess.check_output(["git", "-C", str(args.repo), "rev-parse", "HEAD"], text=True).strip(),
                "playwright": importlib.metadata.version("playwright"), "runtime": RUNTIME}
    def save():
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    save()
    failed = False
    try:
        with sync_playwright() as playwright:
            options = {"headless": True, "ignore_default_args": ["--disable-back-forward-cache"]}
            if args.chrome:
                options.update(executable_path=args.chrome, args=["--no-sandbox"])
            else:
                options["channel"] = "chromium"  # Full Chrome's unified headless, not chrome-headless-shell.
            browser = playwright.chromium.launch(**options)
            evidence["browser"] = {"version": browser.version, "executable": args.chrome or playwright.chromium.executable_path,
                                   "launch": options}
            cases = [("minimal", lambda result: minimal(browser, ui, result))]
            if not args.minimal_only:
                cases += [("pylab_ready", lambda result: pylab(browser, ui, result, lab_source=PylabRecoveryBrowserTests.LAB, mirror=args.mirror)),
                          ("pylab_booting", lambda result: pylab(browser, ui, result, lab_source=PylabRecoveryBrowserTests.LAB, gate=True, mirror=args.mirror))]
            try:
                for name, run in cases:
                    result = {"name": name, "passed": False}
                    evidence["cases"].append(result)
                    save()
                    try:
                        run(result)
                        result["passed"] = True
                        print(f"PASS {name}", flush=True)
                    except Exception as error:
                        result["error"] = str(error)
                        failed = True
                        print(f"FAIL {name}: {error}", flush=True)
                        if name == "minimal":
                            break  # An incapable browser does not test the app's BFCache recovery.
                    finally:
                        save()
            finally:
                browser.close()
    except Exception as error:
        evidence["setup_error"] = str(error)
        failed = True
        print(f"FAIL setup: {error}", flush=True)
    finally:
        save()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
