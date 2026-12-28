"""Compose procedural sound effects from explicit Python values.

Synthesis and lifecycle belong to the shared ``sfx.js`` module (extracted
crunch-code primitives, MIT; see ``vendor/crunch-code-LICENSE``): no samples,
no autoplay, playback starts only from the user gesture that presses Play.
"""
from __future__ import annotations

import json
import math
import pysaiyanweboo as ui
from pswlib import parts as partslib  # #710: split out of pysaiyanweboo.py
from pswlib import shared as sharedlib  # #710: split out of pysaiyanweboo.py
from ironlib.html_structure import tag, trusted_html

__all__ = ["effect_html", "EFFECTS"]

# 🎛 Each effect and the values its sfx.js primitive takes (the defaults Play uses); a tuple is a choice, its first the default
# (``type``: the waveform of a tone, the filter of a noise).
EFFECTS = {
    "tone": {"f": 880, "f2": 0, "type": ("triangle", "sine", "square", "sawtooth"), "dur": 0.25, "vol": 0.16, "wet": 0.2, "pan": 0},
    "noise": {"f": 2400, "f2": 0, "type": ("bandpass", "lowpass", "highpass", "lowshelf", "highshelf", "peaking", "notch", "allpass"),
              "q": 1.2, "dur": 0.12, "vol": 0.2, "wet": 0.1, "pan": 0},
    "clink": {"base": 2600, "vol": 0.06, "decay": 0.22, "partials": 5, "wet": 0.18, "pan": 0},
    "glass": {"gain": 1, "pan": 0},
}


def effect_html(effect: str = "clink", *, id: str, module_base: str,
                title: str = "Sound effect", volume: float = 0.7,
                nonce: str | None = None, params: dict | None = None,
                edit: bool = False, wav: str | None = None) -> str:
    """Generate opt-in controls backed by the shared sfx.js primitives.

    Serve the existing PSWB js/sfx.js from ``module_base``.  Play calls
    ``Sfx.init()`` inside the click gesture, then the named primitive;
    Stop disposes the context so a later Play re-initializes cleanly.
    ``params`` overrides the effect's values (keys of ``EFFECTS[effect]``);
    ``edit`` shows them as fields that Play reads; ``wav`` (a ``.wav`` file
    name) adds 💾, which renders the same sound offline (``renderSfx``) and
    downloads it as 16-bit PCM (``wavBlob``).
    """
    key = sharedlib._element_id(id)
    sharedlib._spec_text(title, "title", limit=120, required=True)
    if effect not in EFFECTS:
        raise ValueError("unsupported effect")
    if type(volume) not in (int, float) or not 0 <= volume <= 1:
        raise ValueError("volume must be from 0 to 1")
    if not isinstance(module_base, str):
        raise ValueError("module paths must be text")
    values = {**{name: value[0] if isinstance(value, tuple) else value for name, value in EFFECTS[effect].items()},
              **_checked(effect, {} if params is None else params)}
    if wav is not None and (not isinstance(wav, str) or not wav.endswith(".wav") or not wav[:-4]
                            or not all(c.isascii() and (c.isalnum() or c in "-_") for c in wav[:-4])):
        raise ValueError("wav must be a file name such as clink.wav")
    # 🧹 One script for every card of its kind (with 💾 or without): each card carries its own values, so a page that shows several
    # cards runs the same text, and a view says it once (#689).
    bindings = ("Sfx", "prepareGlass", "breakGlass") + (("renderSfx", "wavBlob") if wav else ())
    source = (sharedlib._shared_module_import(module_base, "sfx.js", bindings)
              + "for(const box of document.querySelectorAll('[data-sfx-effect]:not([data-sfx-bound])"
              + ("[data-sfx-file]" if wav else ":not([data-sfx-file])") + "')){box.dataset.sfxBound='';"
                "const status=box.querySelector('[data-sfx-status]'),"
                "playButton=box.querySelector('[data-sfx-play]'),"
                "stopButton=box.querySelector('[data-sfx-stop]'),"
                "wavButton=box.querySelector('[data-sfx-wav]');"
                "const base=JSON.parse(box.dataset.sfxValues),volume=Number(box.dataset.sfxVolume),effect=box.dataset.sfxEffect;"
                "const opts=()=>{const o={...base};"
                "for(const field of box.querySelectorAll?.('[data-sfx-param]')??[])"
                "o[field.name]=field.type==='number'?Number(field.value):field.value;return o;};"
                "const sound=(s,o)=>{if(effect==='tone')s.tone(o);else if(effect==='noise')s.noise(o);"
                "else if(effect==='clink')s._clink(o);else{prepareGlass();breakGlass(s,o.gain,o.pan);}};"
                "let sfx=null,stopping=false;"
                "playButton.onclick=()=>{if(stopping)return;"
                "if(!sfx)sfx=new Sfx();sfx.setVolume(volume);"
                "sfx.init();sound(sfx,opts());"
                "status.textContent=sfx.soundState().state;};"
                "stopButton.onclick=async()=>{if(stopping||!sfx)return;"
                "stopping=true;playButton.disabled=stopButton.disabled=true;"
                "status.textContent='stopping';"
                "try{await sfx.dispose();status.textContent='stopped';}"
                "catch{status.textContent='Could not stop audio.';}"
                "finally{sfx=null;stopping=false;playButton.disabled=stopButton.disabled=false;}};"
              + ("wavButton.onclick=async()=>{wavButton.disabled=true;"
                 "try{const buffer=await renderSfx(s=>sound(s,opts()),{volume});"
                 "const link=Object.assign(document.createElement('a'),"
                 "{download:box.dataset.sfxFile,href:URL.createObjectURL(wavBlob(buffer))});"
                 "link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);"
                 "status.textContent='💾 '+link.download;}"
                 "catch{status.textContent='Could not render audio.';}"
                 "finally{wavButton.disabled=false;}};" if wav else "")
              + "}\n")
    fields = "".join(_field(name, value, EFFECTS[effect][name]) for name, value in values.items()) if edit else ""
    controls = (('<div class="ui-studio-row">' + fields + '</div>' if fields else "")
                + '<button type="button" class="ui-button" data-sfx-play>Play</button> '
                '<button type="button" class="ui-button" data-sfx-stop>Stop</button>'
                + (' <button type="button" class="ui-button" data-sfx-wav title="WAV">💾</button>' if wav else "")
                + '<p class="ui-status" role="status" data-sfx-status></p>')
    return (tag("section", trusted_html(partslib.card(title=title, trusted_html=controls)),
                attrs={"id": key, "data-sfx-effect": effect, "data-sfx-values": json.dumps(values), "data-sfx-volume": json.dumps(volume),
                       **({"data-sfx-file": wav} if wav else {})})
            + sharedlib.module_script(source, nonce=nonce))


def _checked(effect: str, params) -> dict:
    """``params`` for ``effect``: its own keys only, a choice one of its own, every other value a finite number."""
    if not isinstance(params, dict):
        raise ValueError("params must be a mapping")
    for name, value in params.items():
        if name not in EFFECTS[effect]:
            raise ValueError(f"{effect} takes no {name!r}")
        if isinstance(EFFECTS[effect][name], tuple):
            if value not in EFFECTS[effect][name]:
                raise ValueError(f"unsupported {effect} {name}")
        elif type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number")
    return params


def _field(name: str, value, choices) -> str:
    """One editable value (its name is a key of ``EFFECTS``): a number field, or a choice (``choices``, a tuple) as a select."""
    if isinstance(choices, tuple):
        options = "".join(f'<option{" selected" if kind == value else ""}>{kind}</option>' for kind in choices)
        return f'<label>{name} <select class="ui-input" name="{name}" data-sfx-param>{options}</select></label>'
    unit = {"f": " (Hz)", "f2": " (Hz)", "base": " (Hz)", "dur": " (s)", "decay": " (s)"}.get(name, "")
    return (f'<label>{name}{unit} <input class="ui-input" type="number" step="any" name="{name}" '
            f'value="{json.dumps(value)}" data-sfx-param></label>')
