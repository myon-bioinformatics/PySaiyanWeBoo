"""Repository-specific orchestration for declarative CI; reusable acquisition stays in gh_identity."""
from __future__ import annotations

import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RICH_MARKDOWN_PINS = (
    ("ascii_artist", "fd3e60c8b65e0815e6b0577d5f5d809a28e69129", "ascii_artist.py", "68e8d49842d2f7e1895efa459c9705218e94a746"),
    ("markdown", "18048711e0df3cffdac8494b8f7519e08a86aece", "markdown.py", "d12170f471328409f59947971d111a35b2227d9e"),
    ("DRAgoWing", "13b50e4c51632b8f0af7391bb2cf2b884bf20ba8", "dragowing.py", "a84db914cdf62ce47ec37506391b92c7033108c4"),
    ("DRAgoWing", "13b50e4c51632b8f0af7391bb2cf2b884bf20ba8", "vendor/tools/stdlib_min/plotly_min.py", "58c62205e68e4b77024f9af775a62e3de1dde90c"),
    ("QueRyu", "03b7b8196f07695a84f0f59db60e226010390a6d", "queryu.py", "69be677d2657b0e796f02207a17c4bcfa4b25d55"),
    ("QueRyu", "03b7b8196f07695a84f0f59db60e226010390a6d", "queryulib/__init__.py", "2446b45f5d896685b038b61bb82043fbf3eb4b45"),
    ("QueRyu", "03b7b8196f07695a84f0f59db60e226010390a6d", "queryulib/task_queue.py", "fe9361f05d2828ae0f411dee18a6ec743d4dd261"),
    ("QueRyu", "03b7b8196f07695a84f0f59db60e226010390a6d", "queryulib/diagram_records.py", "4509ce232ff3c532b34d646eeb54c99c228e5d23"),
    ("BlueProbe", "e240d0ea36d35fd3a3d58d2ecf41c5d222a117ba", "blueprobe.py", "0fa0d0f6c1ebdc7a42c3b1758f66446cec2bcfc1"),
    ("xprobe", "460338005679e7e3e0fb2a285bb3408e6063018f", "xprobe.py", "39f2925a4c629f704480500cf654a61303f66bc6"),
    ("yourself", "9250d94b2b0ceb1326481dc67b3548ec4eba8572", "yourself.py", "85eabe1fbb083d5b4facf46b284196b3eb41e36a"),
    ("PythDRagoras", "b09e47688f9b2678835dfd485ef065e7cd071e14", "pythdragoras.py", "dc7427cdf7769c8a67a5de8a19deec5ece16bd87"),
    ("PythDRagoras", "b09e47688f9b2678835dfd485ef065e7cd071e14", "pythlib/matrix_factors.py", "b558ba373f8de8714740793291346ee7315c04ed"),
    ("TalkCompress", "7fabad65dbb48125515a92a2984b948e518c4245", "RulePeerCodec/numeric_rows.py", "f6bc58a01599d2d3887644ee6f2f4b408fd291da"),
    ("CaChereCyCle", "19834b721cfad7e9c786adfaae69e2fcceabbb1b", "cacherecycle.py", "38b839b3460407dbd645956588ab9c04bb4fe045"),
)


def stage_rich_sources(root, provider, *, pins=RICH_MARKDOWN_PINS):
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


def rich_markdown(gh_identity):
    spec = importlib.util.spec_from_file_location("_pswb_ci_gh_identity", gh_identity)
    if spec is None or spec.loader is None:
        raise ValueError("gh_identity source is required")
    provider = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = provider
    spec.loader.exec_module(provider)
    evidence = ROOT / "build/test-results/rich-markdown-runtime"
    evidence.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rich-markdown-", dir=os.environ.get("RUNNER_TEMP")) as directory:
        sources = Path(directory)
        stage_rich_sources(sources, provider)
        for version in ("3.12", "3.15"):
            destination = evidence / f"python-{version}.json"
            destination.unlink(missing_ok=True)
            env = dict(os.environ, RICH_MARKDOWN_SOURCE_ROOT=str(sources),
                       RICH_MARKDOWN_EVIDENCE_DIR=str(evidence),
                       RICH_MARKDOWN_EXPECTED_PYTHON=version)
            subprocess.run(
                ["uv", "run", "--no-project", "--python", version, "python", "-S",
                 "-m", "unittest", "discover", "-s", "tests", "-p",
                 "test_rich_markdown_integration.py", "-v"],
                cwd=ROOT, env=env, check=True,
            )
            if not destination.is_file() or not destination.stat().st_size:
                raise ValueError(f"missing runtime evidence: {destination}")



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
            subprocess.run(
                ["npx", "playwright", "screenshot", "--browser=chromium",
                 "--viewport-size=" + viewport, origin + "/" + route,
                 str(UI_EVIDENCE / filename)], cwd=ROOT, check=True,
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
    args = [sys.executable, "-S", ".browser-test-kit/tools/btk.py",
            action, str(UI_EVIDENCE),
            "--captures", ",".join(name for _, name, _ in UI_CAPTURES),
            "--sha", os.environ["EXPECTED_SHA"],
            "--run-id", os.environ["GITHUB_RUN_ID"],
            "--run-attempt", os.environ["GITHUB_RUN_ATTEMPT"]]
    if command == "seal-ui":
        args.extend(("--project", "chromium", "--stage", os.environ["CAPTURE_STAGE"]))
    else:
        args.extend(("--expect", "chromium"))
    return subprocess.run(args, cwd=ROOT, check=False).returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("rich-markdown", "capture-ui", "seal-ui", "check-ui", "probe-ui"))
    parser.add_argument("--gh-identity", type=Path)
    args = parser.parse_args(argv)
    if args.command == "rich-markdown":
        if args.gh_identity is None:
            parser.error("rich-markdown requires --gh-identity")
        rich_markdown(args.gh_identity)
    elif args.command == "capture-ui":
        capture_ui()
    else:
        return ui_evidence(args.command)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
