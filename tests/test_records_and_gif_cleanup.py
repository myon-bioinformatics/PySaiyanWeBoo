"""Regression tests for downloadText and GIF maker Blob URL cleanup (#1268)."""

from pathlib import Path
import shutil
import subprocess
import unittest

from pswlib import sources as sourceslib


ROOT = Path(__file__).resolve().parent.parent


class TestRecordsAndGifCleanup(unittest.TestCase):
    def test_download_text_contract(self):
        snippet = sourceslib._js_take("records.js", "downloadText")
        self.assertIn('type="application/json;charset=utf-8"', snippet)
        self.assertIn("text instanceof Blob?text:new Blob([text],{type})", snippet)
        self.assertIn("URL.createObjectURL(blob)", snippet)
        self.assertIn("setTimeout(()=>URL.revokeObjectURL(a.href),1000)", snippet)

    def test_gif_maker_revokes_url_on_pagehide(self):
        text = (ROOT / "pswlib" / "assets" / "gif.js").read_text(encoding="utf-8")
        start = text.index("function bindMaker")
        body = text[start:start + 1200]
        self.assertIn('window.addEventListener("pagehide"', body)
        self.assertIn("URL.revokeObjectURL(url)", body)
        self.assertIn("url = null", body)

    @unittest.skipUnless(shutil.which("node"), "node is required for runtime check")
    def test_download_text_runtime_no_double_wrap(self):
        snippet = sourceslib._js_take("records.js", "downloadText").replace("export ", "", 1)
        script = f"""
const assert = require("node:assert/strict");
const created = [];
const revoked = [];
const timers = [];
const a = {{ href: "", download: "", clicked: false, click() {{ this.clicked = true; }} }};
global.document = {{ createElement: (tag) => (assert.equal(tag, "a"), a) }};
global.URL = {{
  createObjectURL(blob) {{ created.push(blob); return "blob:test/" + created.length; }},
  revokeObjectURL(url) {{ revoked.push(url); }},
}};
global.setTimeout = (fn, ms) => {{ timers.push({{ fn, ms }}); return timers.length; }};
{snippet}
const existing = new Blob(["abc"], {{ type: "image/gif" }});
downloadText("a.gif", existing, "image/gif");
assert.equal(created[0], existing);
assert.equal(created[0].type, "image/gif");
assert.equal(a.download, "a.gif");
assert.equal(a.clicked, true);
assert.equal(timers[0].ms, 1000);
timers[0].fn();
assert.deepEqual(revoked, ["blob:test/1"]);

downloadText("b.json", "{{}}");
assert.ok(created[1] instanceof Blob);
assert.equal(created[1].type, "application/json;charset=utf-8");
assert.equal(timers[1].ms, 1000);
"""
        proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)


if __name__ == "__main__":
    unittest.main()
