"""Compose procedural sound effects from explicit Python values.

Synthesis and lifecycle belong to the shared ``sfx.js`` module (extracted
crunch-code primitives, MIT; see ``vendor/crunch-code-LICENSE``).  This is
the effect/event-sync complement to the Tone.js score player in
``pswlib.tonejs``: no samples, no autoplay, playback starts only from the
user gesture that presses Play.
"""
from __future__ import annotations

import json
import pysaiyanweboo as ui
from .html import tag, trusted_html

__all__ = ["effect_html", "EFFECTS"]

EFFECTS = ("tone", "noise", "clink", "glass")


def effect_html(effect: str = "clink", *, id: str, module_base: str,
                title: str = "Sound effect", volume: float = 0.7,
                nonce: str | None = None) -> str:
    """Generate opt-in controls backed by the shared sfx.js primitives.

    Serve the existing PSWB js/sfx.js from ``module_base``.  Play calls
    ``Sfx.init()`` inside the click gesture, then the named primitive;
    Stop disposes the context so a later Play re-initializes cleanly.
    """
    key = ui._element_id(id)
    ui._spec_text(title, "title", limit=120, required=True)
    if effect not in EFFECTS:
        raise ValueError("unsupported effect")
    if type(volume) not in (int, float) or not 0 <= volume <= 1:
        raise ValueError("volume must be from 0 to 1")
    if not isinstance(module_base, str):
        raise ValueError("module paths must be text")
    play = {
        "tone": "sfx.tone({f:880,type:'triangle',dur:0.25,vol:0.16,wet:0.2});",
        "noise": "sfx.noise({dur:0.12,vol:0.2,type:'bandpass',f:2400,q:1.2,wet:0.1});",
        "clink": "sfx._clink({base:2600,vol:0.06,decay:0.22,partials:5});",
        "glass": "prepareGlass();breakGlass(sfx,1,0);",
    }[effect]
    source = (ui._shared_module_import(module_base, "sfx.js",
                                       ("Sfx", "prepareGlass", "breakGlass"))
              + f"const box=document.getElementById({json.dumps(key)}),"
                "status=box.querySelector('[data-sfx-status]'),"
                "playButton=box.querySelector('[data-sfx-play]'),"
                "stopButton=box.querySelector('[data-sfx-stop]');"
                "let sfx=null,stopping=false;"
                "playButton.onclick=()=>{if(stopping)return;"
                "if(!sfx)sfx=new Sfx();sfx.setVolume(" + json.dumps(volume) + ");"
                "sfx.init();" + play +
                "status.textContent=sfx.soundState().state;};"
                "stopButton.onclick=async()=>{if(stopping||!sfx)return;"
                "stopping=true;playButton.disabled=stopButton.disabled=true;"
                "status.textContent='stopping';"
                "try{await sfx.dispose();status.textContent='stopped';}"
                "catch{status.textContent='Could not stop audio.';}"
                "finally{sfx=null;stopping=false;playButton.disabled=stopButton.disabled=false;}};\n")
    controls = ('<button type="button" class="ui-button" data-sfx-play>Play</button> '
                '<button type="button" class="ui-button" data-sfx-stop>Stop</button>'
                '<p class="ui-status" role="status" data-sfx-status></p>')
    return (tag("section", trusted_html(ui.card(title=title, trusted_html=controls)),
                attrs={"id": key, "data-sfx-effect": effect})
            + ui.module_script(source, nonce=nonce))
