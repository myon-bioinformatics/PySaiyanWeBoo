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


RENDER_MARKET_PINS = (
    ("ascii_artist", "fd3e60c8b65e0815e6b0577d5f5d809a28e69129", "ascii_artist.py", "68e8d49842d2f7e1895efa459c9705218e94a746"),
    ("markdown", "18048711e0df3cffdac8494b8f7519e08a86aece", "markdown.py", "d12170f471328409f59947971d111a35b2227d9e"),
    ("DRAgoWing", "13b50e4c51632b8f0af7391bb2cf2b884bf20ba8", "dragowing.py", "a84db914cdf62ce47ec37506391b92c7033108c4"),
    ("DRAgoWing", "13b50e4c51632b8f0af7391bb2cf2b884bf20ba8", "vendor/tools/stdlib_min/plotly_min.py", "58c62205e68e4b77024f9af775a62e3de1dde90c"),
    ("QueRyu", "03b7b8196f07695a84f0f59db60e226010390a6d", "queryu.py", "69be677d2657b0e796f02207a17c4bcfa4b25d55"),
    ("QueRyu", "03b7b8196f07695a84f0f59db60e226010390a6d", "queryulib/__init__.py", "2446b45f5d896685b038b61bb82043fbf3eb4b45"),
    ("QueRyu", "03b7b8196f07695a84f0f59db60e226010390a6d", "queryulib/task_queue.py", "fe9361f05d2828ae0f411dee18a6ec743d4dd261"),
    ("QueRyu", "03b7b8196f07695a84f0f59db60e226010390a6d", "queryulib/diagram_records.py", "4509ce232ff3c532b34d646eeb54c99c228e5d23"),
    ("BlueProbe", "8e69855bd442f3874676ea9e5e9eef3e117c0fe4", "blueprobe.py", "a33dffb9580256dbb5d7372d44c9493ea2e7336d"),
    ("SakAnalytics", "6d2a4975cc087eb332a22e0574c2618cc1520387", "sakanalytics.py", "72f0807ddf90b74c4bac34d45e4827d9f94cbada"),
    ("xprobe", "460338005679e7e3e0fb2a285bb3408e6063018f", "xprobe.py", "39f2925a4c629f704480500cf654a61303f66bc6"),
    ("yourself", "9250d94b2b0ceb1326481dc67b3548ec4eba8572", "yourself.py", "85eabe1fbb083d5b4facf46b284196b3eb41e36a"),
    ("PythDRagoras", "b09e47688f9b2678835dfd485ef065e7cd071e14", "pythdragoras.py", "dc7427cdf7769c8a67a5de8a19deec5ece16bd87"),
    ("PythDRagoras", "b09e47688f9b2678835dfd485ef065e7cd071e14", "pythlib/matrix_factors.py", "b558ba373f8de8714740793291346ee7315c04ed"),
    ("TalkCompress", "7fabad65dbb48125515a92a2984b948e518c4245", "RulePeerCodec/numeric_rows.py", "f6bc58a01599d2d3887644ee6f2f4b408fd291da"),
    ("CaChereCyCle", "fef40f5bdf613baa831e4c1ffb421be01b43f51e", "cacherecycle.py", "8ae404d3ec14010fc00237f0b47cf1f383b079d8"),
)


def stage_render_sources(root, provider, *, pins=RENDER_MARKET_PINS):
    """Place the exact, existing test-only provider blobs; fail before use on mismatch."""
    for repository, revision, path, blob in pins:
        data = provider.public_github_raw_bytes(
            "myon-bioinformatics/" + repository, path, revision,
        )
        if provider.git_blob_sha(data) != blob:
            raise ValueError(f"source blob mismatch: {repository}/{path}")
        target = root / repository / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def stage_browser_observer():
    """Stage the same reviewed BlueProbe blob used by RenderMarket, test-only."""
    pins = tuple(row for row in RENDER_MARKET_PINS if row[0] == "BlueProbe")
    if len(pins) != 1:
        raise ValueError("expected one canonical BlueProbe source pin")
    provider = _cli_args.load_vendored(
        "pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py"
    )
    stage_render_sources(ROOT / "build/asset-observer-sources", provider, pins=pins)


def render_market():
    provider = _cli_args.load_vendored(
        "pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py"
    )
    evidence = ROOT / "build/test-results/render-market-runtime"
    evidence.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="render-market-", dir=os.environ.get("RUNNER_TEMP")) as directory:
        sources = Path(directory)
        stage_render_sources(sources, provider)
        for version in ("3.12", "3.15"):
            destination = evidence / f"python-{version}.json"
            destination.unlink(missing_ok=True)
            for suffix in ("json", "html"):
                (evidence / f"assets-python-{version}.{suffix}").unlink(missing_ok=True)
            env = dict(os.environ, RENDER_MARKET_SOURCE_ROOT=str(sources),
                       RENDER_MARKET_EVIDENCE_DIR=str(evidence),
                       RENDER_MARKET_EXPECTED_PYTHON=version)
            _run(
                ["uv", "run", "--no-project", "--python", version, "python", "-S",
                 "-m", "unittest", "discover", "-s", "tests", "-p",
                 "test_render_market*.py", "-v"],
                cwd=ROOT, env=env,
            )
            if not destination.is_file() or not destination.stat().st_size:
                raise ValueError(f"missing runtime evidence: {destination}")
            for suffix in ("json", "html"):
                artifact = evidence / f"assets-python-{version}.{suffix}"
                if not artifact.is_file() or not artifact.stat().st_size:
                    raise ValueError(f"missing asset observation evidence: {artifact}")
        left, right = (
            json.loads((evidence / f"assets-python-{version}.json").read_text(encoding="utf-8"))
            for version in ("3.12", "3.15")
        )
        # Exact semantic parity, never equality of machine-dependent timings.
        if left["contract"] != right["contract"]:
            raise ValueError("asset observation contract differs across Python versions")



UI_CAPTURES = (
    ("examples/index.html", "web-ui-desktop-1440x900.png", "1440,900"),
    ("examples/index.html", "web-ui-mobile-390x844.png", "390,844"),
    ("contract/v1/example.html", "web-ui-contract-v1-desktop-1440x900.png", "1440,900"),
    ("contract/v1/example.html", "web-ui-contract-v1-mobile-390x844.png", "390,844"),
    ("examples/github-like.html", "web-ui-github-like-desktop-1440x900.png", "1440,900"),
    ("examples/github-like.html", "web-ui-github-like-mobile-390x844.png", "390,844"),
)
UI_EVIDENCE = ROOT / "screenshot-evidence"


def capture_ui():
    """Use the existing test server and Playwright CLI; write each image once."""
    from support import serve_directory

    UI_EVIDENCE.mkdir(parents=True, exist_ok=True)
    server, origin = serve_directory(ROOT / "build/site", port=8000)
    try:
        for route, filename, viewport in UI_CAPTURES:
            _run(
                ["npx", "playwright", "screenshot", "--browser=chromium",
                 "--viewport-size=" + viewport, origin + "/" + route,
                 str(UI_EVIDENCE / filename)], cwd=ROOT,
            )
    finally:
        server.shutdown()
        server.server_close()
        server.thread.join()


def ui_evidence(command):
    """Pass the original capture names and current run identity to BrowserTestKit."""
    action = {"seal-ui": "write-capture-evidence",
              "check-ui": "check-capture-evidence",
              "probe-ui": "probe-capture-rejections"}[command]
    args = [sys.executable, "-S", ".browser-test-kit/btk.py",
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
    res = _run(
        ["uv", "run", "--locked", "--group", "gradio", "python", "-m", "unittest",
         "-v", *("tests.integration.pages_browser." + name for name in names)],
        cwd=ROOT, check=False,
    )
    return int(res.returncode if res.returncode is not None else 1)


def platform_adapter_document():
    """Use the existing PSWB adapter API and BTK's native adapter-set contract."""
    import pysaiyanweboo as ui

    return {"schema": "btk-platform-adapters/1", "adapters": {
        name: ui.btk_adapter(name) for name in sorted(ui.BTK_ADAPTERS)
    }}


def platform_summary(source, destination, note):
    result = _run(
        [sys.executable, "-S", "-m", "btklib.platform_probe", "summary", str(source)],
        cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / ".browser-test-kit")},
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
    from support import serve_directory

    platform = ROOT / "build/platform"
    adapters = platform / "adapters"
    results = platform / "app-results"
    adapters.mkdir(parents=True, exist_ok=True)
    results.mkdir(parents=True, exist_ok=True)
    document = adapters / "adapter-set.json"
    document.write_text(json.dumps(platform_adapter_document(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    browser, profile = os.environ["BROWSER"], os.environ["PROFILE"]
    server, _ = serve_directory(ROOT / "build/site", port=8000)
    try:
        collect = _run(
            ["uv", "run", "--locked", "--group", "gradio", "python",
             "-m", "btklib.platform_probe", "collect",
             "--browser", browser, "--profile", profile, "--adapter", str(document),
             "--widths", "320", "384", "--width-step", "8", "--out", str(results),
             "--evidence-dir", str(results / "{adapter}" / (os.environ["RUNNER_OS"] + "-" + browser + "-" + profile))],
            cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / ".browser-test-kit")}, check=False,
        )
        summary = platform_summary(
            results, platform / "summary.txt",
            "Local example pages; Pixel and iPhone profiles are emulation, not devices; Playwright WebKit is not Safari.",
        )
        return 1 if collect.returncode or summary else 0
    finally:
        server.shutdown()
        server.server_close()
        server.thread.join()


def platform_report():
    matrix = ROOT / "matrix"
    platform_summary(matrix / "dataset.json", matrix / "summary.txt",
                     "Per-engine decode evidence: artifact platform-web-ui-matrix, collected/*/photo-evidence/*.json")
    shutil.copytree(ROOT / "collected", matrix / "collected")


def follow_main_check():
    if not (ROOT / ".junit-tools/xprobe.py").is_file():
        _run(
            ["git", "clone", "--quiet", "--depth", "1", "--filter=blob:none", "--sparse",
             "https://github.com/myon-bioinformatics/xprobe", ".junit-tools"],
            cwd=ROOT,
        )
        _run(["git", "-C", ".junit-tools", "sparse-checkout", "set", "--no-cone", "/xprobe.py"], cwd=ROOT)
    res = _run(["uv", "run", "--locked", "pytest", "-q"], cwd=ROOT, check=False)
    return int(res.returncode if res.returncode is not None else 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("render-market", "stage-browser-observer", "capture-ui", "seal-ui", "check-ui", "probe-ui",
                                            "configure-webkit-apt", "platform-tests", "platform-probe",
                                            "platform-report", "follow-main-check"))
    args = parser.parse_args(argv)
    if args.command == "render-market":
        render_market()
    elif args.command == "stage-browser-observer":
        stage_browser_observer()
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
    elif args.command == "follow-main-check":
        return follow_main_check()
    else:
        return ui_evidence(args.command)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
