"""The shared transport doesn't own TOON, CSV or the underlying data."""
import shutil
import subprocess
import unittest

from pswlib.element_appearance import studio_inspector_html
from pswlib.studio_data import studio_data_client_js, studio_data_html, studio_data_view_parts


class StudioDataTests(unittest.TestCase):
    def test_existing_chrome_operates_on_escaped_native_controls(self):
        panel = studio_data_html("table", {"toon": "TOON <原本>", "result": "計算値"},
                                 open_accept=".toon,.csv", saves={"toon": "TOON を保存"})
        wrapped = studio_inspector_html(scope="table", intermediate_html=panel)
        self.assertTrue(wrapped.startswith('<details data-studio-inspector="table">'))
        self.assertIn('<option value="toon">TOON &lt;原本&gt;</option>', wrapped)
        self.assertIn('id="table-intermediate-view" hidden tabindex="0"', wrapped)
        self.assertIn('data-chrome-copy="中間データ"', wrapped)
        self.assertIn('type="file" accept=".toon,.csv"', wrapped)
        self.assertIn('data-studio-data-save="toon" data-chrome-io="TOON を保存"', wrapped)
        picker, view = studio_data_view_parts("doc", {"toon": "TOON"}, selector_id="doc-layer")
        self.assertIn('for="doc-layer"', picker)
        self.assertNotIn("<pre", picker)
        self.assertIn('id="doc-layer-view"', view)
        with self.assertRaises(ValueError):
            studio_data_html("table", {"": "ambiguous"})
        with self.assertRaises(ValueError):
            studio_data_html('broken" id="noise', {"toon": "TOON"})

    @unittest.skipUnless(shutil.which("node"), "node not available")
    def test_switching_views_clears_old_async_copy_target_and_io_is_explicit(self):
        check = r"""
const assert = require("node:assert/strict");
(async () => {
  const event = extra => Object.assign({
    callbacks: {}, addEventListener(kind, fn) { this.callbacks[kind] = fn; },
    emit(kind) { return this.callbacks[kind]?.(); }
  },extra);
  const select = event({value: "", options: [{value: ""}, {value: "toon"}, {value: "result"}]});
  const text = {hidden: false, textContent: "stale"};
  const input = event({value: "", files: []});
  const button = event({dataset: {studioDataSave: "toon"}});
  const panel = {
    querySelector(s) { return {"[data-studio-data-select]": select, "[data-studio-data-text]": text,
      "[data-studio-data-open]": input}[s]; },
    querySelectorAll() { return [button]; },
  };
  const pending = [], errors = [], actions = [];
  const refresh = bindStudioData(panel, {
    read: key => key === "toon" ? new Promise((resolve, reject) => pending.push({resolve, reject})) : "=A1+1 <b>2</b>\n",
    open: file => actions.push(["open", file.name]),
    save: kind => actions.push(["save", kind]),
    onError: err => errors.push(err.message),
  });
  assert.deepEqual(actions, []);
  assert.deepEqual(text, {hidden: true, textContent: ""});
  select.value = "toon"; const old = refresh();
  select.value = "result"; await select.emit("change");
  pending[0].resolve("old"); await old;
  assert.deepEqual(text, {hidden: false, textContent: "=A1+1 <b>2</b>\n"});
  select.value = "toon"; const newer = refresh();
  assert.deepEqual(text, {hidden: true, textContent: ""});
  select.value = ""; await select.emit("change");
  pending[1].reject(new Error("obsolete")); await newer;
  assert.deepEqual(errors, []);
  assert.deepEqual(text, {hidden: true, textContent: ""});
  input.files = [{name: "matrix.toon"}]; input.value = "selected"; input.emit("change");
  button.emit("click");
  assert.equal(input.value, "");
  assert.deepEqual(actions, [["open", "matrix.toon"], ["save", "toon"]]);
  const contexts = [];
  const hosted = bindStudioData(panel, {select, text, observe:false,
    read: (key, context) => { contexts.push(context); return new Promise(resolve => pending.push({resolve})); },
  });
  select.value = "toon";
  const rendered = hosted("explicit render turn");
  hosted.clear();
  pending[2].resolve("old authored source");
  await rendered;
  assert.deepEqual(contexts, ["explicit render turn"]);
  assert.deepEqual(text, {hidden: true, textContent: ""});
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
        subprocess.run(["node", "-"], input=studio_data_client_js() + check, text=True, check=True)
