"""Audit actual wheel/sdist and isolated installed behavior with canonical providers."""
import json
import os
import sys
import tarfile
import zipfile
from email.parser import BytesParser
from pathlib import Path

import pytest

from support import cli_args, ROOT
from scripts.ci_checks import RENDER_MARKET_PINS, TOON_PINS, stage_render_sources


# Same audited provider as DRAgoWing's distribution regression.
AUDIT_PIN = (
    "CaChereCyCle", "db6044fbabd2d83337bfdf2e71ab700a2edc62f9",
    "cccclib/distribution.py", "d6288f9fe880a3ab9a43fd3d8fec563f91fd86a1",
)
LIBRARY_PATHS = ("pysaiyanweboo.py", "pswlib/__init__.py", "pswlib/render_market.py", "pswlib/mathml.py", "pswlib/tonejs.py", "pswlib/html.py", "pswlib/browser.py")
FORBIDDEN = (
    "tests/*", "docs/*", "examples/*", "reports/*", "build/*",
    "scripts/*", "tools/*", "vendor/*", "contract/*", "workbench/*",
    ".github/*", "ci/*", "render_market.py", "rich_markdown.py",
    "*/__pycache__/*", "*.pyc",
)


@pytest.mark.skipif(os.environ.get("PSWB_DISTRIBUTION_CHECK") != "1",
                    reason="distribution check is enabled by the existing tooling CI")
def test_built_distribution_outside_checkout(tmp_path):
    """Build once, audit with CCCC, and verify actual installed imports and rendering."""
    provider = cli_args.load_vendored(
        "pysaiyanweboo_distribution_gh_identity", ROOT / "vendor/gh_identity.py")
    staged = tmp_path / "sources"
    markdown_pin, = (pin for pin in RENDER_MARKET_PINS
                     if pin[0] == "markdown" and pin[2] == "markdown.py")
    stage_render_sources(staged, provider, pins=(AUDIT_PIN, markdown_pin, *TOON_PINS))
    audit = cli_args.load_vendored(
        "pysaiyanweboo_distribution_audit",
        staged / AUDIT_PIN[0] / AUDIT_PIN[2],
    ).audit_distribution

    def run(*args, cwd=tmp_path):
        return cli_args.run_command(
            cli_args.Command(list(map(str, args))), cwd=cwd,
            check=True, timeout=180,
        ).stdout

    dist = tmp_path / "dist"
    run("uv", "build", "--python", sys.executable, "--out-dir", dist, cwd=ROOT)
    wheel, = dist.glob("*.whl")
    sdist, = dist.glob("*.tar.gz")

    def payload_contract(artifact, required):
        # CCCC owns archive observation. PSWB owns the exact runtime file
        # allowlist, so a newly added module needs an explicit distribution decision.
        receipt = audit(artifact, required=required, forbidden=FORBIDDEN)
        extra_python = sorted(
            path for path in receipt["members"]
            if path.endswith((".py", ".pyi")) and path not in LIBRARY_PATHS
        )
        return receipt, extra_python

    for archive, required in (
        (wheel, LIBRARY_PATHS),
        (sdist, (*LIBRARY_PATHS, "pyproject.toml", "LICENSE")),
    ):
        report, extra_python = payload_contract(archive, required)
        assert report["passed"] and not extra_python, (report, extra_python)

    # Byte equality is deliberately separate from CCCC's path inventory.
    with zipfile.ZipFile(wheel) as archive:
        for path in LIBRARY_PATHS:
            assert archive.read(path) == (ROOT / path).read_bytes(), path
        assert any(name.endswith(".dist-info/licenses/LICENSE")
                   or name.endswith(".dist-info/LICENSE")
                   for name in archive.namelist())
        metadata, = (name for name in archive.namelist()
                     if name.endswith(".dist-info/METADATA"))
        assert not BytesParser().parsebytes(archive.read(metadata)).get_all("Requires-Dist")

    with tarfile.open(sdist, "r:gz") as archive:
        # The canonical inventory already validated a single enclosing root.
        prefix = archive.getnames()[0].split("/", 1)[0]
        for path in (*LIBRARY_PATHS, "pyproject.toml", "LICENSE"):
            with archive.extractfile(f"{prefix}/{path}") as member:
                assert member.read() == (ROOT / path).read_bytes(), path

    # Deliberate name mutation on a disposable copy of the real wheel. This
    # checks the same consumer contract, never installs the invalid archive,
    # and makes no claim that the unchanged RECORD authenticates the mutation.
    mutant = tmp_path / "distribution-mutant.whl"
    with zipfile.ZipFile(wheel) as source, zipfile.ZipFile(
        mutant, "w", compression=zipfile.ZIP_DEFLATED
    ) as changed:
        for info in source.infolist():
            name = ("render_market.py" if info.filename == "pswlib/render_market.py"
                    else info.filename)
            changed.writestr(name, source.read(info))
        changed.writestr("pswlib/unapproved_probe.py", b"# synthetic negative input\\n")
        changed.writestr("examples/unapproved_probe.md", b"synthetic negative input\\n")
    report, extra_python = payload_contract(mutant, LIBRARY_PATHS)
    assert not report["passed"]
    assert report["missing"] == ["pswlib/render_market.py"]
    assert report["unexpected"] == ["examples/unapproved_probe.md", "render_market.py"]
    assert extra_python == ["pswlib/unapproved_probe.py", "render_market.py"]

    target = tmp_path / "installed"
    run("uv", "pip", "install", "--python", sys.executable,
        "--target", target, "--no-deps", wheel)

    code = r"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

base, provider = (Path(arg).resolve() for arg in sys.argv[1:])
sys.path[:0] = [str(base), str(provider)]
import pysaiyanweboo as ui
assert "pswlib" not in sys.modules and "markdown" not in sys.modules
assert importlib.util.find_spec("render_market") is None
from pswlib import render_market as market
from pswlib import browser, html as html_authoring, mathml, tonejs
import pswlib
assert "markdown" not in sys.modules and "toon_format" not in sys.modules
for module, relative in (
    (ui, "pysaiyanweboo.py"),
    (pswlib, "pswlib/__init__.py"),
    (market, "pswlib/render_market.py"),
    (mathml, "pswlib/mathml.py"),
    (tonejs, "pswlib/tonejs.py"),
    (html_authoring, "pswlib/html.py"),
    (browser, "pswlib/browser.py"),
):
    assert Path(module.__file__).resolve() == base / relative
assert html_authoring.tag("x-test", "A < B") == "<x-test>A &lt; B</x-test>"
assert 'provider["setCurrentItem"]' in browser.mount_html("ol", id="items",
    module="./js/current-item.js", entry="setCurrentItem", args=[0])
audio = tonejs.player_html([tonejs.note("A4", 250000)], id="audio",
                           module_base="./pswb", tone_module="./tone.js")
assert "bindPlannedAudio" in audio and "data-tone-plan" in audio
import markdown as md
assert Path(md.__file__).resolve() == provider / "markdown.py"
assert market.fence_renderers() == {"pswb-blocks": ui.page_fence_html, "mathml": market.mathml_block_html}
sys.path.insert(0, str(provider.parent / "toon-format/toon-python/src"))
import toon_format
assert Path(toon_format.__file__).resolve() == provider.parent / "toon-format/toon-python/src/toon_format/__init__.py"
blocks = [{"type": "text", "text": "配布検査 <fixture>"}]
source = "# Distribution\n\n" + md.code_block(
    json.dumps(blocks, ensure_ascii=False), "pswb-blocks") + "\n" + md.code_block(
    mathml.math(mathml.mfrac(1, 2)), "mathml") + "\n" + md.code_block(
    toon_format.dumps({"renderer": "math", "value": {"frac": [{"sub": ["x", 1]}, 2]}}), "toon")
body = md.markdown_to_html(source, fence_renderers=market.fence_renderers(toon=toon_format))
page = market.render_document(source, markdown=md, toon=toon_format,
                              cards=[('確認 <fixture>', '# Summary')])
assert '<div class="ui-grid">' in page and '確認 &lt;fixture&gt;' in page
assert "配布検査 &lt;fixture&gt;" in body
assert "<mfrac><mn>1</mn><mn>2</mn></mfrac>" in body
assert "<mfrac><msub><mi>x</mi><mn>1</mn></msub><mn>2</mn></mfrac>" in body
assert body in page and "<script" not in page
print(json.dumps({
    "body": hashlib.sha256(body.encode("utf-8")).hexdigest(),
    "page": hashlib.sha256(page.encode("utf-8")).hexdigest(),
}, sort_keys=True))
"""
    # Isolated stdlib interpreter, cwd outside checkout, exact origin assertions.
    expected = json.loads(run(sys.executable, "-I", "-S", "-c", code,
                              ROOT, staged / "markdown"))
    actual = json.loads(run(sys.executable, "-I", "-S", "-c", code,
                            target, staged / "markdown"))
    assert actual == expected
