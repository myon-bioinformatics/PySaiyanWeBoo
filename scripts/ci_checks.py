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
    "myon-bioinformatics/MAKIMONO", "c53afa9a9de7388c4cec3d7269ac8b9065bdb2d9",
    "makimonolib/render_sources.json", "3ead0b2b2ad9c178f2c111e36a1e7f0fbdfbe64a",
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
    ("TopOntoLogy", "3f4e4573f5bda9b71d634d4ea5aa8613477cf656", "topontology.py", "c52fc025857740113bfa7cad45a0c6d7c79521ec"),
    ("TopOntoLogy", "3f4e4573f5bda9b71d634d4ea5aa8613477cf656", "topolib/__init__.py", "dd9061fcc304a806bf06b5a8ba4bf2860801fdab"),
    ("TopOntoLogy", "3f4e4573f5bda9b71d634d4ea5aa8613477cf656", "topolib/onto_path.py", "922ecd19e3f8a43ff36415b51fac53c81c0b3958"),
    ("TopOntoLogy", "3f4e4573f5bda9b71d634d4ea5aa8613477cf656", "topolib/checkout-roots.json", "bfe28a1413fb6ece66c50299779588c62f44ee9d"),
    ("TaxOntOy", "4a8f0b372e067783744c95c2005f252685315018", "otl-relations.json", "7d49a5c4600642a8604f143c0c4e154298a210cc"),
    ("ONTO", "ad55d69334c8b1c5363a34eb8d335fdecf26d782", "ontolib/__init__.py", "1140176650a53f54d0536dcdb70cc457b8e09b28"),
    ("ONTO", "ad55d69334c8b1c5363a34eb8d335fdecf26d782", "ontolib/knowledgegraph.py", "1c1f85a574f7b757d00d8e413f44642094f5b0b0"),
    ("OnTautoLogy", "f7f75928f6ae0e631ecce0bfa80cb2f5ab1e4b34", "tautolib/__init__.py", "ae7d74ce7f9fd4d8c5cf84a17ecf1729aa0315b0"),
    ("OnTautoLogy", "f7f75928f6ae0e631ecce0bfa80cb2f5ab1e4b34", "tautolib/ontautology_graphs.py", "352123482caa2d123023e0fdd70348c994afc221"),
    ("OnTautoLogy", "4b675a7d6a3d352ff8cfbfaa9b83d81c5887d0f4", "ontautology.py", "6587f8d519c5435f0ff330eef6a144d6e2525668"),
)


def render_market_pins(provider):
    """Read the immutable MAKIMONO declaration using the existing source verifier.

    The declaration is data, not executable configuration. Host-local
    providers are assembled by PSWB; external sources are staged by the
    existing Git blob gate. Test-only fixtures remain local to this CI.
    """
    repository, revision, path, blob = RENDER_SOURCE_DEFINITION
    data = provider.public_github_raw_bytes(repository, path, revision)
    if provider.git_blob_sha(data) != blob:
        raise ValueError("render source definition blob mismatch")
    definition = json.loads(data)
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
        data = provider.public_github_raw_bytes(
            repository if "/" in repository else "myon-bioinformatics/" + repository,
            path, revision,
        )
        if provider.git_blob_sha(data) != blob:
            raise ValueError(f"source blob mismatch: {repository}/{path}")
        target = root / repository / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


# Browser-test fixtures use the same immutable source/blob gate as the
# existing browser contracts (DRAgoWing comes from MAKIMONO's existing pin):
# the sensory face's SSIS signal, and NagoyAction's CI energy estimate for
# the Sfx cost receipt (MAKIMONO #380).
BROWSER_FIXTURE_PINS = (
    ("SciSeqInfSuites", "9b242e9620a7b38a3d57f7bbdcdf2e9f6b3eea72", "ssislib/__init__.py", "597b517ab5ef1c32ce5c34fdfd9cdcedbb588f82"),
    ("SciSeqInfSuites", "9b242e9620a7b38a3d57f7bbdcdf2e9f6b3eea72", "ssislib/signal.py", "db7e624d5237e5deeb3e5a9609c361e0b6df558c"),
    ("SciSeqInfSuites", "9b242e9620a7b38a3d57f7bbdcdf2e9f6b3eea72", "ssislib/waveform_compare.py", "07ed6908871bdfc27e3e61a8f478cc720930203b"),
    ("NagoyAction", "b50e7f853f2bdbf8aa9db97b9f88689ee41af2af", "nagoyaction.py", "13f13393f5ca018e0bd8c288d82bef4dd6301b38"),
)


def stage_browser_sources():
    """Stage the same reviewed browser-test providers used by RenderMarket."""
    names = {"BlueProbe", "ascii_artist", "markdown"}
    provider = _cli_args.load_vendored(
        "pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py"
    )
    reviewed = render_market_pins(provider)
    pins = tuple(row for row in reviewed if row[0] in names)
    if len(pins) != len(names) or {row[0] for row in pins} != names:
        raise ValueError("expected one canonical source pin per browser-test provider")
    figures = tuple(row for row in reviewed if row[0] == "DRAgoWing")
    if sum(row[2] == "dragowing.py" for row in figures) != 1:
        raise ValueError("expected canonical DRAgoWing source")
    stage_render_sources(ROOT / "build/browser-sources", provider,
                         pins=pins + figures + BROWSER_FIXTURE_PINS)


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
    provider = _cli_args.load_vendored(
        "pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py"
    )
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
        if "RenderMarketMathBrowserTests" in names:
            provider = _cli_args.load_vendored(
                "pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py"
            )
            pins = tuple(row for row in render_market_pins(provider)
                         if row[0] in {"markdown", "ascii_artist", "DRAgoWing", "toon-format/toon-python",
                                       "FluidFullSpeedSimulation"})
            if any(sum(row[0] == name for row in pins) != 1
                   for name in ("markdown", "ascii_artist")) or not any(
                row[0] == "toon-format/toon-python" for row in pins
            ):
                raise ValueError("expected canonical Markdown, ascii_artist and TOON source pins")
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
    import pysaiyanweboo as ui

    return {"schema": "btk-platform-adapters/1", "adapters": {
        name: ui.btk_adapter(name) for name in sorted(ui.BTK_ADAPTERS)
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


def stage_junit_importer(root=ROOT):
    provider = _cli_args.load_vendored(
        "pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py"
    )
    stage_render_sources(root / ".junit-tools", provider, pins=(JUNIT_IMPORTER_PIN,))


def follow_main_check():
    stage_junit_importer()
    res = _run(["uv", "run", "--locked", "pytest", "-q"], cwd=ROOT, check=False)
    return int(res.returncode if res.returncode is not None else 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("render-market", "stage-browser-sources", "capture-ui", "seal-ui", "check-ui", "probe-ui",
                                            "configure-webkit-apt", "platform-tests", "platform-probe",
                                            "platform-report", "follow-main-check", "stage-junit-importer"))
    args = parser.parse_args(argv)
    if args.command == "render-market":
        render_market()
    elif args.command == "stage-browser-sources":
        stage_browser_sources()
    elif args.command == "capture-ui":
        capture_ui()
    elif args.command == "configure-webkit-apt":
        configure_webkit_apt()
    elif args.command == "platform-tests":
        return platform_tests()
    elif args.command == "platform-probe":
        return platform_probe()
    elif args.command == "platform-report":
        platform_report()
    elif args.command == "stage-junit-importer":
        stage_junit_importer()
    elif args.command == "follow-main-check":
        return follow_main_check()
    else:
        return ui_evidence(args.command)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
