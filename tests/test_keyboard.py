"""⌨️ The virtual PC keyboard: PC rows, one-shot Shift, persistent CapsLock,
caret-aware editing, EN/あ state, and physical-key mirroring."""
import unittest

from pswlib import parts as partslib
from pswlib import sources as sourceslib
from support import node26, node_js


class KeyboardHtmlTests(unittest.TestCase):
    def test_default_rows_are_a_pc_keyboard(self):
        flat = [key for row in partslib.DEFAULT_KEYBOARD_ROWS for key in row]
        for key in "qwertyuiopasdfghjklzxcvbnm1234567890":
            self.assertIn(key, flat)
        for key in ("Tab", "CapsLock", "Shift", "Backspace", "Enter", "Space", "Lang"):
            self.assertIn(key, flat)
        self.assertEqual(flat.count("Shift"), 2)          # left and right, as on a PC

    def test_markup_binds_target_and_paints_toggle_state(self):
        kb = partslib.keyboard_html(target_id="prompt-box", id="kb")
        self.assertIn('data-ui-keyboard data-ui-lang="en"', kb)
        self.assertIn('data-ui-keyboard-target="prompt-box"', kb)
        for key in ("Shift", "CapsLock", "Lang"):
            self.assertIn(f'data-ui-key="{key}" data-ui-wide="true" aria-pressed="false"', kb)
        self.assertIn('aria-label="Backspace">⌫</button>', kb)
        self.assertIn('aria-label="Caps Lock">⇪</button>', kb)
        self.assertIn('aria-label="Japanese / English">EN</button>', kb)
        self.assertIn('data-ui-key="q">q</button>', kb)   # letters announce themselves
        self.assertIn("data-ui-active", partslib.keyboard_css())
        self.assertIn("export function pressKey", sourceslib.js_source("keyboard.js"))

    def test_custom_rows_keep_the_old_shape(self):
        custom = partslib.keyboard_html([[{"key": "a", "label": "A", "wide": True}, "Enter"]])
        self.assertIn('data-ui-key="a" data-ui-wide="true">A</button>', custom)
        self.assertIn('data-ui-key="Enter" data-ui-wide="true" aria-label="Enter">⏎</button>', custom)

    def test_refuses_broken_specs(self):
        for bad in ([], [[]], [[{"label": "missing-key"}]], [[""]], "qwerty"):
            with self.assertRaises(ValueError):
                partslib.keyboard_html(bad)
        with self.assertRaises(ValueError):
            partslib.keyboard_html(label=" ")
        with self.assertRaises(ValueError):
            partslib.keyboard_html(target_id="not an id")


@unittest.skipUnless(node26(), "Node 26 for the keyboard script")
class KeyboardScriptTests(unittest.TestCase):
    def test_press_key_edits_at_the_caret_with_pc_modifiers(self):
        node_js(r"""
import assert from "node:assert/strict";
import {keyText, pressKey} from "./js/keyboard.js";
class FakeEvent { constructor(type, init = {}) { this.type = type; Object.assign(this, init); } }
globalThis.CustomEvent = FakeEvent; globalThis.Event = FakeEvent; globalThis.InputEvent = FakeEvent;
const button = key => { const attrs = {}; return {dataset: {uiKey: key},
  textContent: key === "Lang" ? "EN" : key,
  getAttribute: n => attrs[n] ?? null, setAttribute: (n, v) => { attrs[n] = v; },
  removeAttribute: n => { delete attrs[n]; }}; };
const keyboard = target => {
  const buttons = ["1","q","a","Shift","CapsLock","Lang","Backspace","Enter","Tab","Space"].map(button);
  const events = [];
  const box = {dataset: {uiKeyboardTarget: "t", uiLang: "en"},
               querySelectorAll: () => buttons, dispatchEvent: e => events.push(e.detail)};
  globalThis.document = {getElementById: id => (id === "t" ? target : null)};
  return {box, buttons, events};
};
const field = (tagName, value, start = value.length, end = start) =>
  ({tagName, value, selectionStart: start, selectionEnd: end, form: null, inputs: [],
    focus() {}, dispatchEvent(e) { this.inputs.push(e); },
    setRangeText(text, from, to) { this.value = this.value.slice(0, from) + text + this.value.slice(to);
      this.selectionStart = this.selectionEnd = from + text.length; }});
const byKey = (buttons, key) => buttons.find(b => b.dataset.uiKey === key);

assert.equal(keyText("q", true, true), "q");          // shift XOR caps for letters
assert.equal(keyText("1", false, true), "1");         // caps never shifts digits
assert.equal(keyText("1", true), "!");

const target = field("TEXTAREA", "x");
const {box, buttons, events} = keyboard(target);
pressKey(box, "Shift");
assert.equal(byKey(buttons, "q").textContent, "Q");   // modifier state is painted
pressKey(box, "q"); pressKey(box, "q");
assert.equal(target.value, "xQq");                    // shift was one-shot
pressKey(box, "CapsLock"); pressKey(box, "a"); pressKey(box, "a");
assert.equal(target.value, "xQqAA");                  // caps persists
pressKey(box, "Lang"); pressKey(box, "q");
assert.equal(box.dataset.uiLang, "ja");
assert.equal(byKey(buttons, "Lang").textContent, "あ");
assert.equal(events.at(-1).lang, "ja");               // romaji still goes in as-is

const sel = field("TEXTAREA", "abcd", 1, 3);
const kb2 = keyboard(sel);
pressKey(kb2.box, "q");
assert.equal(sel.value, "aqd");                       // selection replaced at the caret
pressKey(kb2.box, "Backspace");
assert.equal(sel.value, "ad");
assert.equal(sel.inputs.at(-1).inputType, "deleteContentBackward");

let submitted = 0;
const input = field("INPUT", "a");
input.form = {requestSubmit: () => { submitted += 1; }};
const kb3 = keyboard(input);
pressKey(kb3.box, "Enter"); pressKey(kb3.box, "Tab");
assert.equal(input.value, "a");                       // single-line: no newline/tab text
assert.equal(submitted, 1);
console.log("ok");
""")
