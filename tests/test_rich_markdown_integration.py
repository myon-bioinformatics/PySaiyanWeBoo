"""Actual producer/consumer integration using test-only, SHA-verified source files."""
import os
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCES = os.environ.get("RICH_MARKDOWN_SOURCE_ROOT")


@unittest.skipUnless(SOURCES, "explicit rich Markdown source fixture not staged")
class RichMarkdownIntegrationTests(unittest.TestCase):
    def test_existing_renderers_and_verified_temporary_cache(self):
        code = '''
import base64, hashlib, json, runpy, sys, tempfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

root, staged = map(Path, sys.argv[1:])
sys.path[:0] = [str(root), *(str(staged / name) for name in
                             ("ascii_artist", "markdown", "DRAgoWing", "QueRyu"))]
import ascii_artist as aa
import dragowing as dw
import markdown as md
import pysaiyanweboo as ui
import queryu
assert Path(ui.__file__).resolve() == root / "pysaiyanweboo.py"
for module, name, filename in ((aa, "ascii_artist", "ascii_artist.py"),
                               (dw, "DRAgoWing", "dragowing.py"),
                               (md, "markdown", "markdown.py"),
                               (queryu, "QueRyu", "queryu.py")):
    assert Path(module.__file__).resolve() == staged / name / filename
api = runpy.run_path(str(root / "examples/rich_markdown.py"))
source = api["sample_markdown"]()
render = api["render_rich_markdown"]
expected = render(source)
assert "架空データ" in expected
assert '<figure class="ui-flow"' in expected
assert 'data-flow-connector="both"' in expected
assert '<figure class="ascii-artist-axis"' in expected
assert '<progress' in expected and 'value="21"' in expected and 'max="24"' in expected
assert "ui-stat-value" in expected and "data-ui-tabs" in expected
assert "<details" in expected and "<table" in expected
assert "<script" not in expected
assert 'class="language-ascii-flow"' in md.markdown_to_html(source)

class Figures(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "img" and attrs.get("src", "").startswith("data:image/svg+xml;base64,"):
            self.images.append(base64.b64decode(attrs["src"].split(",", 1)[1], validate=True))

figures = Figures()
figures.feed(expected)
assert len(figures.images) == 4
assert all(ET.fromstring(svg).tag.endswith("svg") for svg in figures.images)
assert "12.8" in figures.images[0].decode() and "3.2" in figures.images[0].decode()
with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as temp:
    temp.write(source)
    temp.seek(0)
    assert render(temp.read()) == expected
with queryu.temporary_compressed(spool_limit=32, max_bytes=1 << 20) as cache:
    cache.write(source.encode("utf-8"))
    assert cache.sha256 == hashlib.sha256(source.encode("utf-8")).hexdigest()
    with cache.restore() as raw:
        assert render(raw.read().decode("utf-8")) == expected

interactive = render(api["sample_markdown"](interactive=True), interactive=True)
assert "scatter3d" in interactive and "Plotly.newPlot" in interactive
assert all(f'id="rich-figure-{n}"' in interactive for n in range(1, 5))
assert "plotly" in interactive
print(hashlib.sha256(expected.encode()).hexdigest())
'''
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-c", code, str(ROOT), str(Path(SOURCES).resolve())],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout.strip(), r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
