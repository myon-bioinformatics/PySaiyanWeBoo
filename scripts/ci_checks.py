"""Repository-specific orchestration for declarative CI; reusable acquisition stays in gh_identity."""
from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.pswb_support import cli_args as _cli_args


def _run(argv: list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None,
         check: bool = True) -> _cli_args.CommandResult:
    res = _cli_args.run_command(_cli_args.Command(argv), cwd=cwd, env=env)
    if check and res.returncode != 0:
        raise subprocess.CalledProcessError(
            res.returncode if res.returncode is not None else 1,
            argv,
            res.stdout,
            res.stderr,
        )
    return res


# The scroll owns reusable renderer/provider source definitions. The host
# owns the fixture-only sources used by its integration tests.
RENDER_SOURCE_DEFINITION = (
    "myon-bioinformatics/MAKIMONO", "d5949769c040b312c08352316f99f532cfd90a72",
    "makimonolib/render_sources.toon", "0e2d307023e941c116ea12556f2d9f0717dfd256",
)

RENDER_MARKET_FIXTURE_PINS = (
    ("QueRyu", "03b7b8196f07695a84f0f59db60e226010390a6d", "queryu.py", "69be677d2657b0e796f02207a17c4bcfa4b25d55"),
    ("QueRyu", "03b7b8196f07695a84f0f59db60e226010390a6d", "queryulib/__init__.py", "2446b45f5d896685b038b61bb82043fbf3eb4b45"),
    ("QueRyu", "03b7b8196f07695a84f0f59db60e226010390a6d", "queryulib/task_queue.py", "fe9361f05d2828ae0f411dee18a6ec743d4dd261"),
    ("QueRyu", "03b7b8196f07695a84f0f59db60e226010390a6d", "queryulib/diagram_records.py", "4509ce232ff3c532b34d646eeb54c99c228e5d23"),
    ("SakAnalytics", "6d2a4975cc087eb332a22e0574c2618cc1520387", "sakanalytics.py", "72f0807ddf90b74c4bac34d45e4827d9f94cbada"),
    ("xprobe", "c65c8770e2aaf2726d1fe13324f176e1aa211488", "xprobe.py", "2c6887988da89030ed94430ae0fd976696e198d3"),
    ("yourself", "b5b12f9cdc449b677411e604c52a95b1170ca057", "yourself.py", "9d29b7d2accf39e3996761566fe8cf86a98fb5ed"),
    ("PythDRagoras", "b09e47688f9b2678835dfd485ef065e7cd071e14", "pythdragoras.py", "dc7427cdf7769c8a67a5de8a19deec5ece16bd87"),
    ("PythDRagoras", "b09e47688f9b2678835dfd485ef065e7cd071e14", "pythlib/matrix_factors.py", "b558ba373f8de8714740793291346ee7315c04ed"),
    ("PythDRagoras", "8b4e349a0110eca1fcb369753117948fb81ebb7d", "pythlib/conditions.py", "56dbfdf73b135def21d80225d54bb56d706d03f9"),
    ("FluidFullSpeedSimulation", "5609cca8df9bd3fac43555bc4770fbb115174c2e", "fluidlib/link_chain.py", "a78182aee2a402eac7ac9dff768c76dc700afb6d"),
    ("CaChereCyCle", "fef40f5bdf613baa831e4c1ffb421be01b43f51e", "cacherecycle.py", "8ae404d3ec14010fc00237f0b47cf1f383b079d8"),
    # 📦 TopOntoLogy carries its providers (ONTO, OnTautoLogy and the owners that file names) as pinned copies under vendor/.
    ("TopOntoLogy", "32fc30ba6db7da47cbdd0ea9c025e38f53caf33b", "topontology.py", "cbb75d45124de95b667147f11351f18cca5ec529"),
    ("TopOntoLogy", "32fc30ba6db7da47cbdd0ea9c025e38f53caf33b", "topolib/__init__.py", "d640cea9d54c0b4befc9e2b9fa4ba60460351bcb"),
    ("TopOntoLogy", "32fc30ba6db7da47cbdd0ea9c025e38f53caf33b", "vendor/onto.py", "466d777202885151de0304a739076ca6a1ebef5b"),
    ("TopOntoLogy", "32fc30ba6db7da47cbdd0ea9c025e38f53caf33b", "vendor/ontolib/__init__.py", "8431a964cbd529aa1d9d8693922a2f060a0946d0"),
    ("TopOntoLogy", "32fc30ba6db7da47cbdd0ea9c025e38f53caf33b", "vendor/ontolib/graph_algorithms.py", "92e3660e46b676de0584d5edc43cfd7b4a8fb716"),
    ("TopOntoLogy", "32fc30ba6db7da47cbdd0ea9c025e38f53caf33b", "vendor/tautolib/__init__.py", "acfe1141e96fc3ce3ce116453d59c13e6144536a"),
    ("TopOntoLogy", "32fc30ba6db7da47cbdd0ea9c025e38f53caf33b", "vendor/tautolib/ontautology_graphs.py", "4d3750670497abc80f16c6918b3df47a6ffca98d"),
    ("TopOntoLogy", "32fc30ba6db7da47cbdd0ea9c025e38f53caf33b", "vendor/pythlib/__init__.py", "7cdbe25ebc7b1b8309b74b77495c4adf923f9f9f"),
    ("TopOntoLogy", "32fc30ba6db7da47cbdd0ea9c025e38f53caf33b", "vendor/pythlib/conditions.py", "da5c59d3d5cfc85a4f23f866f25512907622a899"),
    ("TopOntoLogy", "32fc30ba6db7da47cbdd0ea9c025e38f53caf33b", "vendor/gh_identity.py", "2c81a801a846ae67e706532043d37de3913c39d5"),
    ("TopOntoLogy", "32fc30ba6db7da47cbdd0ea9c025e38f53caf33b", "vendor/xprobe.py", "2019c12fbe7307de25231d3e34b44c95a6e7c484"),
    ("TaxOntOy", "4a8f0b372e067783744c95c2005f252685315018", "otl-relations.json", "7d49a5c4600642a8604f143c0c4e154298a210cc"),
    ("OnTautoLogy", "4b675a7d6a3d352ff8cfbfaa9b83d81c5887d0f4", "ontautology.py", "6587f8d519c5435f0ff330eef6a144d6e2525668"),
)


def render_market_pins(provider):
    """Read the immutable MAKIMONO declaration (📜 TOON) using the existing source verifier.

    The declaration is data, not executable configuration. Host-local
    providers are assembled by PSWB; external sources are staged by the
    existing Git blob gate. Test-only fixtures remain local to this CI.
    """
    import pswlib   # 🏷 finds the held ironlib (vendor/ironlib)
    from ironlib.json_structure import parse_toon  # the checkout's Ironmate copy; a sparse CI entry never needs it

    repository, revision, path, blob = RENDER_SOURCE_DEFINITION
    data = provider.remote_file_bytes(repository, path, revision)
    if provider.git_blob_sha(data) != blob:
        raise ValueError("render source definition blob mismatch")
    definition = parse_toon(data)
    if definition["schema"] != "makimono-render-sources/1":
        raise ValueError("unsupported render source definition")
    recipe = definition["recipes"]["rich-markdown"]
    selected = recipe["required"] + recipe["optional"]
    if len(selected) != len(set(selected)):
        raise ValueError("duplicate render provider")
    pins = []
    for name in selected:
        spec = definition["providers"][name]
        if spec["placement"] == "host":
            if spec["repository"] != "myon-bioinformatics/PySaiyanWeBoo":
                raise ValueError("unexpected host provider")
            continue
        if spec["placement"] != "source":
            raise ValueError("unknown render source placement")
        repository = spec["repository"].removeprefix("myon-bioinformatics/")
        for source in spec["files"]:
            pins.append((repository, spec["commit"], source["path"], source["blob_sha"]))
    pins.extend(RENDER_MARKET_FIXTURE_PINS)
    # Ordinary DOM tests and isolated renderer/browser fixtures share one
    # accepted BlueProbe revision from the existing vendor lock.
    dom, = (row for row in json.loads((ROOT / "vendor.lock.json").read_text())["files"]
            if row["destination"] == "vendor/blueprobe.py")
    pins.append((dom["repository"].removeprefix("myon-bioinformatics/"),
                 dom["commit"], dom["source"], dom["blob_sha"]))
    destinations = [(row[0], row[2]) for row in pins]
    if len(destinations) != len(set(destinations)):
        raise ValueError("duplicate render source destination")
    return tuple(pins)


def stage_render_sources(root, provider, *, pins=None):
    """Place exact selected provider blobs; fail before use on mismatch."""
    if pins is None:
        pins = render_market_pins(provider)
    for repository, revision, path, blob in pins:
        data = provider.remote_file_bytes(
            repository if "/" in repository else "myon-bioinformatics/" + repository,
            path, revision,
        )
        if provider.git_blob_sha(data) != blob:
            raise ValueError(f"source blob mismatch: {repository}/{path}")
        target = root / repository / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def render_market_checkout(provider):
    """Observe the shared checkout once, independently of the Actions event."""
    checkout = provider.checkout_tree_identity(ROOT)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        event = provider.actions_environment_identity()
        # This workflow uses the default actions/checkout ref. Do not use the
        # event SHA as a replacement for the locally observed commit or tree.
        if (not event["repository"] or not event["event_sha"]
                or checkout["commit_sha"] != event["event_sha"]
                or (checkout["repository"] or "").casefold() != event["repository"].casefold()):
            raise ValueError("RenderMarket checkout differs from Actions event")
    return checkout


def render_market():
    provider = _gh_identity()
    evidence = ROOT / "build/test-results/render-market-runtime"
    evidence.mkdir(parents=True, exist_ok=True)
    artifacts = {
        version: (
            f"assets-python-{version}.json", f"assets-python-{version}.html",
            f"topology-python-{version}.json",
            f"topology-python-{version}-modern.html",
            f"topology-python-{version}-github-like.html",
        )
        for version in ("3.12", "3.15")
    }
    # Clear both lanes before acquisition or checkout verification can fail.
    for version, artifact_names in artifacts.items():
        for name in (f"python-{version}.json", *artifact_names):
            (evidence / name).unlink(missing_ok=True)
    checkout = render_market_checkout(provider)
    checkout_json = json.dumps(checkout, sort_keys=True)
    with tempfile.TemporaryDirectory(prefix="render-market-", dir=os.environ.get("RUNNER_TEMP")) as directory:
        sources = Path(directory)
        stage_render_sources(sources, provider)
        for version, artifact_names in artifacts.items():
            destination = evidence / f"python-{version}.json"
            env = dict(os.environ, RENDER_MARKET_SOURCE_ROOT=str(sources),
                       RENDER_MARKET_EVIDENCE_DIR=str(evidence),
                       RENDER_MARKET_EXPECTED_PYTHON=version,
                       RENDER_MARKET_CHECKOUT=checkout_json)
            _run(
                ["uv", "run", "--no-project", "--python", version, "python", "-S",
                 "-m", "unittest", "discover", "-s", "tests", "-p",
                 "test_render_market*.py", "-v"],
                cwd=ROOT, env=env,
            )
            if not destination.is_file() or not destination.stat().st_size:
                raise ValueError(f"missing runtime evidence: {destination}")
            if json.loads(destination.read_text(encoding="utf-8"))["checkout"] != checkout:
                raise ValueError(f"checkout evidence differs for Python {version}")
            for name in artifact_names:
                artifact = evidence / name
                if not artifact.is_file() or not artifact.stat().st_size:
                    raise ValueError(f"missing RenderMarket evidence: {artifact}")
        # Exact semantic parity, never equality of machine-dependent timings.
        for kind in ("assets", "topology"):
            left, right = (
                json.loads((evidence / f"{kind}-python-{version}.json").read_text(encoding="utf-8"))
                for version in ("3.12", "3.15")
            )
            if left["contract"] != right["contract"]:
                raise ValueError(f"{kind} contract differs across Python versions")



UI_CAPTURES = (
    ("examples/index.html", "pswb-desktop-1440x900.png", "1440,900"),
    ("examples/index.html", "pswb-mobile-390x844.png", "390,844"),
    ("contract/v1/example.html", "pswb-contract-v1-desktop-1440x900.png", "1440,900"),
    ("contract/v1/example.html", "pswb-contract-v1-mobile-390x844.png", "390,844"),
    ("examples/github-like.html", "pswb-github-like-desktop-1440x900.png", "1440,900"),
    ("examples/github-like.html", "pswb-github-like-mobile-390x844.png", "390,844"),
)
UI_EVIDENCE = ROOT / "screenshot-evidence"


def capture_ui():
    """Use the existing test server and Python Playwright; write each image once."""
    from btk import serve_static
    from playwright.sync_api import sync_playwright

    UI_EVIDENCE.mkdir(parents=True, exist_ok=True)
    with serve_static(ROOT / "build/site", port=8000) as origin, sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for route, filename, viewport in UI_CAPTURES:
                width, height = (int(part) for part in viewport.split(","))
                page = browser.new_page(viewport={"width": width, "height": height})
                try:
                    page.goto(origin + "/" + route, wait_until="load")
                    page.screenshot(path=str(UI_EVIDENCE / filename))
                finally:
                    page.close()
        finally:
            browser.close()


def ui_evidence(command):
    """Pass the original capture names and current run identity to BrowserTestKit."""
    action = {"seal-ui": "write-capture-evidence",
              "check-ui": "check-capture-evidence",
              "probe-ui": "probe-capture-rejections"}[command]
    args = [sys.executable, "-S", ".browsertestkit/btk.py",
            action, str(UI_EVIDENCE),
            "--captures", ",".join(name for _, name, _ in UI_CAPTURES),
            "--sha", os.environ["EXPECTED_SHA"],
            "--run-id", os.environ["GITHUB_RUN_ID"],
            "--run-attempt", os.environ["GITHUB_RUN_ATTEMPT"]]
    if command == "seal-ui":
        args.extend(("--project", "chromium", "--stage", os.environ["CAPTURE_STAGE"]))
    else:
        args.extend(("--expect", "chromium"))
    res = _run(args, cwd=ROOT, check=False)
    return int(res.returncode if res.returncode is not None else 1)



def configure_webkit_apt():
    """Retain the iPhone lane's bounded, official-mirror-only runner workaround."""
    Path("/etc/apt/apt.conf.d/zzz-pswb-webkit-ci").write_text(
        'Acquire::Retries "1";\nAcquire::http::Timeout "15";\n'
        'Acquire::https::Timeout "15";\nAPT::Update::Error-Mode "any";\n',
        encoding="utf-8",
    )
    mirrors = Path("/etc/apt/apt-mirrors.txt")
    if mirrors.is_file():
        original = mirrors.read_bytes()
        entry = b"https://archive.ubuntu.com/ubuntu/\tpriority:"
        lines = original.splitlines(keepends=True)
        for index, line in enumerate(lines):
            if line.startswith(entry) and line[len(entry):].strip().isdigit():
                lines[index] = entry + b"0" + line[len(line.rstrip(b"\r\n")):]
        updated = b"".join(lines)
        if updated != original:
            mirrors.write_bytes(updated)
    _run(["apt-config", "dump", "Acquire::Retries", "Acquire::http::Timeout",
          "Acquire::https::Timeout", "APT::Update::Error-Mode"])


def platform_tests():
    names = os.environ["TESTS"].split()
    if not names or not all(name.isidentifier() for name in names):
        raise ValueError("expected declared platform unittest class names")
    modules = {"RenderMarketMathBrowserTests": "tests.integration.render_market_browser"}
    targets = [modules.get(name, "tests.integration.pages_browser") + "." + name for name in names]
    with tempfile.TemporaryDirectory(prefix="render-market-browser-") as directory:
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join(filter(None, (
            str(ROOT / ".browsertestkit"), env.get("PYTHONPATH"),
        )))
        market = "RenderMarketMathBrowserTests" in names
        if market or "SiteChromeBrowserTests" in names:
            provider = _gh_identity()
            selected = {"markdown", "ascii_artist", "DRAgoWing", "toon-format/toon-python",
                        "FluidFullSpeedSimulation"} if market else {"markdown"}
            pins = tuple(row for row in render_market_pins(provider) if row[0] in selected)
            single = ("markdown", "ascii_artist") if market else ("markdown",)
            if any(sum(row[0] == name for row in pins) != 1 for name in single) or (
                market and not any(row[0] == "toon-format/toon-python" for row in pins)
            ):
                raise ValueError("expected canonical Markdown (and selected RenderMarket) source pins")
            stage_render_sources(Path(directory), provider, pins=pins)
            env["RENDER_MARKET_SOURCE_ROOT"] = directory
        # ⏱ One process per declared class, side by side on half the runner's cores (each keeps its own browser;
        # the probe step runs beside them, and timed drags in WebKit missed their ease with every core taken);
        # outputs are printed whole, in the declared order, and the first failure's exit code is kept.
        from concurrent.futures import ThreadPoolExecutor

        def one(target):
            return _run(["uv", "run", "--locked", "--only-group", "world-test", "python", "-m", "unittest",
                         "-v", target], cwd=ROOT, env=env, check=False)

        with ThreadPoolExecutor(max_workers=min(len(targets), max(1, (os.cpu_count() or 2) // 2))) as pool:
            done = list(pool.map(one, targets))
    codes = []
    for res in done:
        sys.stdout.write(res.stdout or "")
        sys.stderr.write(res.stderr or "")
        codes.append(int(res.returncode if res.returncode is not None else 1))
    return next((code for code in codes if code), 0)


def platform_adapter_document():
    """Use the existing PSWB adapter API and BTK's native adapter-set contract."""
    from pswlib import btk_adapters as btkadapterlib  # #710: adapter descriptions live in pswlib/btk_adapters.py

    return {"schema": "btk-platform-adapters/1", "adapters": {
        name: btkadapterlib.btk_adapter(name) for name in sorted(btkadapterlib.BTK_ADAPTERS)
    }}


def platform_summary(source, destination, note):
    result = _run(
        [sys.executable, "-S", "-m", "btklib.platform_probe", "summary", str(source)],
        cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / ".browsertestkit")},
        check=False,
    )
    destination.write_text(result.stdout, encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as stream:
            stream.write(note + "\n```text\n" + result.stdout + "\n```\n")
    return int(result.returncode if result.returncode is not None else 1)


def platform_probe():
    """Delegate all adapter iteration, layout and click measurements to BTK."""
    from btk import serve_static

    platform = ROOT / "build/platform"
    adapters = platform / "adapters"
    results = platform / "app-results"
    adapters.mkdir(parents=True, exist_ok=True)
    results.mkdir(parents=True, exist_ok=True)
    document = adapters / "adapter-set.json"
    document.write_text(json.dumps(platform_adapter_document(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    browser, profile = os.environ["BROWSER"], os.environ["PROFILE"]
    with serve_static(ROOT / "build/site", port=8000):
        collect = _run(
            ["uv", "run", "--locked", "--only-group", "world-test", "python",
             "-m", "btklib.platform_probe", "collect",
             "--browser", browser, "--profile", profile, "--adapter", str(document),
             "--widths", "320", "384", "--width-step", "8", "--out", str(results),
             "--evidence-dir", str(results / "{adapter}" / (os.environ["RUNNER_OS"] + "-" + browser + "-" + profile))],
            cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / ".browsertestkit")}, check=False,
        )
        summary = platform_summary(
            results, platform / "summary.txt",
            "Local example pages; Pixel and iPhone profiles are emulation, not devices; Playwright WebKit is not Safari.",
        )
        return 1 if collect.returncode or summary else 0


def platform_report():
    matrix = ROOT / "matrix"
    platform_summary(matrix / "dataset.json", matrix / "summary.txt",
                     "Per-engine evidence: artifact platform-pswb-matrix, collected/*/")
    shutil.copytree(ROOT / "collected", matrix / "collected")


JUNIT_IMPORTER_PIN = ("xprobe", "48d62fcb7c70ecd65c1969a68b47ed1e9b5895ee", "xprobe.py", "2fba6ad7c52d1eb212656c8c853fb82da62fdb43")


def _gh_identity():
    return _cli_args.load_vendored(
        "pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py"
    )


def stage_junit_importer(root=ROOT):
    stage_render_sources(root / ".junit-tools", _gh_identity(), pins=(JUNIT_IMPORTER_PIN,))


def follow_main_check():
    stage_junit_importer()
    res = _run(["uv", "run", "--locked", "pytest", "-q"], cwd=ROOT, check=False)
    return int(res.returncode if res.returncode is not None else 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("render-market", "capture-ui", "seal-ui", "check-ui", "probe-ui",
                                            "configure-webkit-apt", "platform-tests", "platform-probe",
                                            "platform-report", "follow-main-check", "stage-junit-importer"))
    args = parser.parse_args(argv)
    dispatch = {
        "render-market": render_market,
        "capture-ui": capture_ui,
        "configure-webkit-apt": configure_webkit_apt,
        "platform-tests": platform_tests,
        "platform-probe": platform_probe,
        "platform-report": platform_report,
        "stage-junit-importer": stage_junit_importer,
        "follow-main-check": follow_main_check,
    }
    handler = dispatch.get(args.command)
    if handler is None:
        return ui_evidence(args.command)
    result = handler()
    return 0 if result is None else result


if __name__ == "__main__":
    raise SystemExit(main())
