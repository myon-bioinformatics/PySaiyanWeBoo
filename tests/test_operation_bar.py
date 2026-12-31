"""The floating surface uses its original controls, not a playback engine."""
import unittest

from pswlib.controls import operation_bar_html
from pswlib.sources import css_source
from support import node26, node_js


class OperationBarTests(unittest.TestCase):
    def test_inline_markup_and_shared_surface(self):
        html = operation_bar_html('<button id="play">Play</button>', label='Sound & "view"')
        self.assertEqual(html, '<div class="ui-operation-bar" data-ui-operation-bar role="group" aria-label="Sound &amp; &quot;view&quot;"><button id="play">Play</button></div>')
        self.assertNotIn('popover=', html)
        manual = operation_bar_html("<button>Next</button>", label="Pages", pin_label='Pin "pages"')
        self.assertEqual(manual.count("data-ui-operation-pin"),1)
        self.assertIn('aria-pressed="false" hidden', manual)
        self.assertIn('aria-label="Pin &quot;pages&quot;"', manual)
        with self.assertRaises(ValueError):
            operation_bar_html("", label="Pages", pin_label="")
        for args in ((None, "Controls"), ("<p></p>", ""), ("<p></p>", None)):
            with self.assertRaises(ValueError):
                operation_bar_html(args[0], label=args[1])
        css = css_source("operation-bar.css")
        self.assertIn(".ui-operation-bar:popover-open", css)
        self.assertIn("env(safe-area-inset-bottom)", css)
        self.assertIn("pointer-events:none", css)
        self.assertIn("var(--ui-operation-clip-bottom,0px)", css)
        self.assertIn("var(--ui-operation-clip-top,0px)", css)

    @unittest.skipUnless(node26(), "Node 26 for the native popover state adapter")
    def test_same_element_lifecycle_and_focus(self):
        node_js(r"""
import assert from "node:assert/strict";
import {bindOperationBar} from "./js/ui.js";
const doc=new EventTarget(), view=new EventTarget(), other={};
doc.defaultView=view;doc.hidden=false;doc.activeElement=other;
let hidden=false,connected=true,opens=0,closes=0,focuses=0;
const control={disabled:false,focus(options){assert.equal(options.preventScroll,true);doc.activeElement=this;focuses++;}};
const bar=new EventTarget(),attrs=new Map(),pin=new EventTarget(),pinAttrs=new Map();
pin.hidden=true;pin.setAttribute=(k,v)=>pinAttrs.set(k,v);
Object.assign(bar,{
 ownerDocument:doc,get isConnected(){return connected},querySelector:()=>pin,
 contains:el=>el===control,closest:()=>hidden?{}:null,
 hasAttribute:k=>attrs.has(k),setAttribute:(k,v)=>attrs.set(k,v),removeAttribute:k=>attrs.delete(k),
 showPopover(){opens++;this.open=true;doc.activeElement=other;},
 hidePopover(){closes++;this.open=false;doc.activeElement=other;}
});
Object.defineProperty(bar,"isConnected",{get:()=>connected});
assert.equal(bindOperationBar(null)(true),false);
assert.equal(bindOperationBar({})(true),false);
// An inaccessible/opaque host cannot position its popover relative to the visible viewport.
view.parent={};const opaque=bindOperationBar(bar);assert.equal(opaque(true),false);assert.equal(pin.hidden,true);delete view.parent;
const set=bindOperationBar(bar);assert.equal(bindOperationBar(bar),set);assert.equal(pin.hidden,false);
assert.equal(pinAttrs.get("aria-pressed"),"false");
doc.activeElement=control;assert.equal(set(true),true);assert.equal(attrs.get("popover"),"manual");assert.equal(doc.activeElement,control);assert.equal(pinAttrs.get("aria-pressed"),"true");
assert.equal(set(true),true);assert.equal(opens,1);
doc.dispatchEvent(new Event("ui-chrome-view"));assert.equal(bar.open,true);
assert.equal(set(false),false);assert.equal(attrs.has("popover"),false);assert.equal(doc.activeElement,control);
assert.equal(closes,1);assert.equal(focuses,2);assert.equal(pinAttrs.get("aria-pressed"),"false");
pin.dispatchEvent(new Event("click"));assert.equal(bar.open,true);pin.dispatchEvent(new Event("click"));assert.equal(bar.open,false);
set(true);hidden=true;doc.dispatchEvent(new Event("ui-chrome-view"));assert.equal(attrs.has("popover"),false);
assert.equal(set(true),false);hidden=false;set(true);connected=false;
doc.dispatchEvent(new Event("ui-view"));assert.equal(attrs.has("popover"),false);connected=true;
set(true);doc.dispatchEvent(new Event("ui-view-loading"));assert.equal(attrs.has("popover"),false);
set(true);doc.hidden=true;doc.dispatchEvent(new Event("visibilitychange"));assert.equal(attrs.has("popover"),false);
assert.equal(set(true),false);doc.hidden=false;set(true);view.dispatchEvent(new Event("pagehide"));assert.equal(attrs.has("popover"),false);
set(true);const toggle=new Event("toggle");Object.defineProperty(toggle,"newState",{value:"closed"});bar.dispatchEvent(toggle);
assert.equal(attrs.has("popover"),false);assert.equal(set(true),true);set(false);
assert.equal(bar.contains(control),true);
""")


if __name__ == "__main__":
    unittest.main()
