"""Compare the observable behavior of inline and hosted modules in Chromium."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import pysaiyanweboo as ui
from support import serve_directory

btk_root = Path(os.environ.get("BROWSER_TEST_KIT", ROOT / ".browser-test-kit-dom"))
if btk_root.is_dir():
    sys.path.insert(0, str(btk_root))
try:
    from btklib.browser_parity import compare_pages
except ModuleNotFoundError as error:
    if error.name not in {"btklib", "btklib.browser_parity"}:
        raise
    raise RuntimeError("Set BROWSER_TEST_KIT to a BrowserTestKit checkout with btklib/browser_parity.py") from error


@contextmanager
def served(directory):
    server, origin = serve_directory(directory)
    try:
        yield origin
    finally:
        server.shutdown()
        server.server_close()


class HostedModulesBrowserTests(unittest.TestCase):
    def test_the_same_view_interactions_match_with_inline_and_hosted_modules(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_views(root / "inline", None)
            self._write_views(root / "hosted", "./vendor")
            with served(root) as origin:
                inline = origin + "/inline/preview/tools/index.html#first"
                hosted = origin + "/hosted/preview/tools/index.html#first"
                self._compare_delivery(
                    inline, hosted,
                    lambda page, url: self._check_views(page, url, 2 if url == inline else 1),
                    "/vendor/js/", ["async-task.js", "records.js", "ui.js"],
                )

    def _write_views(self, root, module_base):
        lab = ui.component_parts("pylab", sources="", module="lab", pyodide="https://example.test/pyodide/", module_base=module_base)
        views = []
        for name in ("first", "second"):
            runbook = {"type": "runbook", "id": name, "books": [
                {"label": "Steps", "runbook": {"key": name, "steps": [
                    {"id": "one", "title": "Step", "command": f"echo {name}"}]}}]}
            document = ui.page_document({"schema": ui.PAGE_SCHEMA, "title": name, "blocks": [runbook]},
                                        module_base=module_base)
            document = document.replace("</body>", lab["html"] + ui.module_script(lab["js"]) + "</body>", 1)
            views.append({"source": f"tools/index.html#{name}", "document": document})
        parts = ui.component_parts("views", views, at="tools/index.html")
        page = ui.render_document(trusted_html=parts["html"] + ui.module_script(parts["js"]), css=parts["css"])
        files = {
            "preview/tools/index.html": page,
            "preview/tools/vendor/js/ui.js": ui.js_source("ui.js"),
            "preview/tools/vendor/js/records.js": ui.js_source("records.js"),
            "preview/tools/vendor/js/async-task.js": ui.js_source("async-task.js"),
        }
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")

    def _check_views(self, p, url, expected_view_listeners):
        statuses = []
        p.add_init_script("""(() => {
            window.copies = [];
            window.viewListeners = 0;
            window.pagehideListeners = 0;
            window.statusEvents = 0;
            Object.defineProperty(navigator, "clipboard", {value: {writeText: async text => copies.push(text)}});
            document.addEventListener("ui-status", () => statusEvents++);
            window.copyBindings = new WeakMap();
            const listen = EventTarget.prototype.addEventListener;
            EventTarget.prototype.addEventListener = function(type, ...args) {
                if (this === document && type === "ui-chrome-view") viewListeners++;
                if (this === window && type === "pagehide") pagehideListeners++;
                if (type === "click" && this.matches?.("[data-ui-copy]"))
                    copyBindings.set(this, (copyBindings.get(this) ?? 0) + 1);
                return listen.call(this, type, ...args);
            };
        })();""")
        p.goto(url)
        for name, before, after in (("first", "todo", "doing"), ("second", "todo", "pass"), ("first", "doing", "pass")):
            p.evaluate("(name) => { location.hash = name; }", name)
            view = p.locator(f"#{name}")
            expect(view).to_be_visible()
            expect(view.locator("[data-ui-pylab]")).to_have_attribute("data-pylab-mounted", "")
            copy = view.locator("[data-ui-copy]")
            self.assertEqual(copy.evaluate("el => copyBindings.get(el)"), 1)
            field = view.locator("select[data-ui-status]")
            item = field.locator("xpath=ancestor::*[@data-ui-item][1]")
            expect(item).to_have_attribute("data-status", before)
            previous = p.evaluate("statusEvents")
            field.evaluate("(el, value) => { el.value = value; el.dispatchEvent(new Event('change')); }", after)
            expect(item).to_have_attribute("data-status", after)
            delta = p.evaluate("statusEvents") - previous
            self.assertEqual(delta, 1)
            statuses.append((name, item.get_attribute("data-status"), delta))
            copy.click()
        p.wait_for_function("copies.length >= 3")
        copies = p.evaluate("copies")
        self.assertEqual(copies, ["echo first", "echo second", "echo first"])
        self.assertEqual(p.evaluate("viewListeners"), expected_view_listeners)
        self.assertEqual(p.evaluate("pagehideListeners"), 2)
        return {"copies": copies, "statuses": statuses}

    def test_worker_delivery_relocation_and_stale_asset_reference(self):
        """A native module Worker uses the real shared client across explicit layouts."""
        import posixpath
        from urllib.parse import quote

        payload = {"value": "日本語🧬", "count": 42}
        expected = {"value": payload, "pending": 0, "closed": True}
        rejected = {"error": "asset HTTP 404", "pending": 0, "closed": True}
        # Domain fixtures, not a new generic mutation generator. Keep the protocol
        # and payload constant while changing the page and dependency placements.
        baseline = ("index.html", "js/async-task.js", "worker/job.mjs", "worker/value.json")
        layouts = {
            "baseline": baseline,
            "page": ("deep/views/index.html", *baseline[1:]),
            "worker": (baseline[0], baseline[1], "jobs/task.mjs", "jobs/value.json"),
            "asset": (*baseline[:3], "data/入力 data.json"),
            "combined": ("nested/views/lab.html", "modules/async-task.js",
                         "jobs/task.mjs", "data/入力 data.json"),
            "stale": ("nested/views/lab.html", "modules/async-task.js",
                      "jobs/task.mjs", "data/入力 data.json"),
        }
        with tempfile.TemporaryDirectory(prefix="pswb-worker-layout-") as directory:
            root = Path(directory)
            provider = ui.js_source("async-task.js")

            def relative(source, target):
                return "./" + posixpath.relpath(target, posixpath.dirname(source) or ".")

            for name, (page_name, module_name, worker_name, asset_name) in layouts.items():
                worker_ref = relative(page_name, worker_name)
                module_ref = relative(page_name, module_name)
                asset_ref = "./value.json" if name == "stale" else relative(worker_name, asset_name)
                script = f"""
import {{workerClient}} from {json.dumps(module_ref)};
const client = workerClient(new Worker(new URL({json.dumps(worker_ref)}, location.href),
                                       {{type: "module"}}), {{timeoutMs: 5000}});
let receipt;
try {{
  receipt = {{value: await client.request(["read"]).promise}};
}} catch (error) {{
  receipt = {{error: error.message}};
}}
receipt.pending = client.pending;
client.close();
receipt.closed = client.closed;
window.workerReceipt = receipt;
"""
                worker = f"""
self.onmessage = async ({{data: [id, command]}}) => {{
  if (command !== "read") {{ postMessage([id, "unexpected command"]); return; }}
  const response = await fetch(new URL({json.dumps(asset_ref)}, import.meta.url));
  if (!response.ok) {{ postMessage([id, "asset HTTP " + response.status]); return; }}
  postMessage([id, null, await response.json()]);
}};
"""
                files = {
                    page_name: "<!doctype html><meta charset=utf-8>" + ui.module_script(script),
                    module_name: provider,
                    worker_name: worker,
                    asset_name: json.dumps(payload, ensure_ascii=False),
                }
                for path, content in files.items():
                    destination = root / name / path
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_text(content, encoding="utf-8")

            with served(root) as origin:
                urls = {name: origin + "/" + name + "/" + quote(paths[0])
                        for name, paths in layouts.items()}

                def exercise(page, url):
                    page.context.route("**/*", lambda route: route.continue_()
                                       if route.request.url.startswith(origin + "/")
                                       else route.abort("blockedbyclient"))
                    page.goto(url, timeout=10_000)
                    page.wait_for_function("window.workerReceipt !== undefined", timeout=12_000)
                    observed = page.evaluate("window.workerReceipt")
                    # A timeout, module-load error or generic failure is not the
                    # intended stale-reference witness.
                    self.assertEqual(observed, rejected if url == urls["stale"] else expected)
                    return observed

                for name in ("page", "worker", "asset", "combined"):
                    with self.subTest(layout=name):
                        reference, candidate = compare_pages(urls["baseline"], urls[name], exercise)
                        self.assertEqual(reference.page_errors, ())
                        self.assertEqual(candidate.page_errors, ())
                        for observation in (reference, candidate):
                            self.assertTrue(all(url.startswith(origin + "/")
                                                for url in observation.requests))
                # The exact negative witness was checked inside the exercise;
                # only an observation difference from BTK is expected here.
                with self.assertRaisesRegex(AssertionError, "Page observations differ"):
                    compare_pages(urls["baseline"], urls["stale"], exercise)

    def test_guide_builds_match_after_copy_filter_status_and_reload(self):
        spec = {"schema": ui.PAGE_SCHEMA, "title": "Guide", "blocks": [
            {"type": "runbook", "id": "sample", "books": [
                {"label": name, "runbook": {"key": f"guide/{name}", "steps": [
                    {"id": "one", "title": "Step", "command": f"echo {name}"}]}}
                for name in ("first", "second")]}]}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "guide.json"
            source.write_text(json.dumps(spec), encoding="utf-8")
            for mode, hosted in (("inline", False), ("hosted", True)):
                ui.guide_site(source, root / mode, features=["-"], dir="preview", hosted_modules=hosted)
            self.assertLess((root / "hosted/preview/index.html").stat().st_size,
                            (root / "inline/preview/index.html").stat().st_size)
            with served(root) as origin:
                # Both the initial navigation and the reload request the modules.
                self._compare_delivery(
                    origin + "/inline/preview/", origin + "/hosted/preview/",
                    self._check_guide, "/vendor/pswb/js/", ["records.js", "ui.js"] * 2,
                )

    def _compare_delivery(self, inline, hosted, exercise, module_path, expected_modules):
        reference, candidate = compare_pages(inline, hosted, exercise)
        self.assertEqual(reference.page_errors, ())
        self.assertEqual(candidate.page_errors, ())
        self.assertEqual([url for url in reference.requests if module_path in url], [])
        self.assertEqual(sorted(url.rsplit("/", 1)[-1] for url in candidate.requests if module_path in url),
                         sorted(expected_modules))

    def _check_guide(self, page, url):
        page.add_init_script("""window.copies = [];
            Object.defineProperty(navigator, 'clipboard', {value: {writeText: async text => copies.push(text)}});""")
        page.goto(url)
        choice = page.locator("#runbook-sample-choice")
        choice.select_option("1")
        panel = page.locator('.ui-choice-panel[data-ui-choice-value="1"]')
        search = panel.locator("input[data-ui-filter]")
        item = panel.locator("[data-ui-item]")
        search.fill("missing-text")
        expect(item).to_be_hidden()
        search.fill("")
        expect(item).to_be_visible()
        panel.locator("[data-ui-copy]").click()
        page.wait_for_function("copies.length > 0")
        copies = page.evaluate("copies")
        self.assertEqual(copies, ["echo second"])
        field = panel.locator("select[data-ui-status]")
        field.select_option("pass")
        expect(item).to_have_attribute("data-status", "pass")
        page.reload()
        expect(choice).to_have_value("1")
        expect(field).to_have_value("pass")
        return copies, choice.input_value(), field.input_value()


if __name__ == "__main__":
    unittest.main()
