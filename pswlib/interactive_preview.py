"""Compose a finite collection of provider-owned screens, not a game engine."""
from __future__ import annotations

import hashlib
import json
from html import escape

_ACTIONS = {"previous", "next", "reset", "seed"}
_FORBIDDEN = {"preview", "frame", "montage", "hypothesis"}
_MAX_SEED = 2**32 - 1


def preview_spec(value, names):
    """Validate the UI contract; each screen's owner validates its own record."""
    fields = {"layout", "revision", "frames", "seed", "direction", "slider", "choices", "buttons", "spell"}
    if not isinstance(value, dict) or value.keys() - fields:
        raise ValueError("preview requires a known field mapping")
    layout = value.get("layout", "standard")
    revision = value.get("revision")
    frames = value.get("frames")
    seed = value.get("seed", 0)
    if layout not in ("standard", "handheld"):
        raise ValueError("preview layout is standard or handheld")
    if not isinstance(revision, str) or not revision.strip() or len(revision) > 200:
        raise ValueError("preview requires a source revision")
    if type(seed) is not int or not 0 <= seed <= _MAX_SEED:
        raise ValueError("preview seed must be an unsigned 32-bit integer")
    if not isinstance(frames, list) or not 1 <= len(frames) <= 32:
        raise ValueError("preview requires 1..32 frames")
    for frame in frames:
        if not isinstance(frame, dict) or frame.keys() != {"label", "screen"}:
            raise ValueError("each preview frame requires label and screen")
        label, screen = frame["label"], frame["screen"]
        if not isinstance(label, str) or not label.strip() or len(label) > 200:
            raise ValueError("preview frame label must be nonempty text")
        if not isinstance(screen, dict) or len(screen) != 1 or not set(screen) <= set(names) - _FORBIDDEN:
            raise ValueError("preview screen requires one selected non-composite provider")
    buttons = value.get("buttons", [])
    if not isinstance(buttons, list) or len(buttons) > 4:
        raise ValueError("preview buttons must be a list of at most four actions")
    seen = set()
    for button in buttons:
        if (not isinstance(button, dict) or button.keys() != {"action", "label"}
                or not isinstance(button["action"], str) or button["action"] not in _ACTIONS
                or button["action"] in seen or not isinstance(button["label"], str)
                or not button["label"].strip() or len(button["label"]) > 100):
            raise ValueError("invalid or duplicate preview button")
        seen.add(button["action"])
    flags = {}
    for flag in ("direction", "slider", "choices", "spell"):
        flags[flag] = value.get(flag, True)
        if type(flags[flag]) is not bool:
            raise ValueError(f"preview {flag} must be boolean")
    if len(frames) > 1 and not (flags["direction"] or flags["slider"] or flags["choices"]
                                or seen & {"previous", "next", "seed"}):
        raise ValueError("multiple preview frames require navigation")
    identity = hashlib.sha256(json.dumps(
        {"revision": revision, "frames": frames}, sort_keys=True,
        ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()).hexdigest()
    return {"layout": layout, "revision": revision, "frames": frames, "seed": seed,
            "buttons": buttons, "identity": identity, **flags}


def preview_css():
    return (
        ".ui-preview{box-sizing:border-box;display:grid;gap:12px;min-width:0;max-width:100%;"
        "padding:12px;border:1px solid var(--ui-border);border-radius:var(--ui-radius);background:var(--ui-panel)}"
        ".ui-preview[data-layout=handheld]{border-radius:24px;background:var(--ui-bg);border:3px solid var(--ui-accent)}"
        ".ui-preview-screen{min-width:0;overflow:auto;border:1px solid var(--ui-border);border-radius:10px;"
        "background:var(--ui-panel);padding:8px}.ui-preview-screen figure{margin:0}"
        ".ui-preview-screen figure img{max-width:100%!important;height:auto}"
        ".ui-preview [hidden]{display:none!important}.ui-preview-controls{min-width:0;display:grid;gap:8px;"
        "border:0;padding:0;margin:0}.ui-preview-controls input,.ui-preview-controls select,.ui-preview-controls textarea"
        "{box-sizing:border-box;width:100%;min-width:0;max-width:100%}"
        ".ui-preview-controls .ui-button{min-height:44px;min-width:44px}"
        ".ui-preview-pad,.ui-preview-actions{display:flex;flex-wrap:wrap;gap:6px;justify-content:center}"
        ".ui-preview-controls label{display:grid;gap:4px}.ui-preview-controls textarea{resize:vertical}"
        ".ui-preview[data-layout=handheld] .ui-preview-pad{display:grid;grid-template-columns:repeat(3,44px);justify-content:center}"
        ".ui-preview[data-layout=handheld] .ui-preview-pad button:first-child{grid-column:2}"
        ".ui-preview[data-layout=handheld] .ui-preview-pad button:nth-child(2){grid-column:1;grid-row:2}"
        ".ui-preview[data-layout=handheld] .ui-preview-pad button:nth-child(3){grid-column:3;grid-row:2}"
        ".ui-preview[data-layout=handheld] .ui-preview-pad button:nth-child(4){grid-column:2;grid-row:3}"
        "@media(min-width:700px){.ui-preview[data-layout=handheld]{grid-template-columns:minmax(0,2fr) minmax(180px,1fr);align-items:start}}"
    )


# Only UI state changes here. The provider has already drawn every screen.
_BIND = r"""
function bindPreview(root) {
  if (!once("interactive-preview", root)) return;
  const q = s => root.querySelector(s), frames = [...root.querySelectorAll(":scope > .ui-preview-screen > [data-frame]")];
  const fields = q(".ui-preview-controls"), seed = q("[data-seed]"), status = q("[data-status]"),
    slider = q("input[type=range]"), choice = q("[data-choice]"), spell = q("[data-spell]");
  const initial = Number(seed.value), count = frames.length, identity = root.dataset.identity;
  let state = {version:1, identity, seed:initial, frame:initial % count};
  const validSeed = n => Number.isInteger(n) && n>=0 && n<=4294967295;
  const show = () => {
    frames.forEach((frame, i) => frame.hidden = i !== state.frame);
    seed.value = String(state.seed);
    if (slider) {
      slider.value = String(state.frame);
      q(".ui-params-value").textContent = String(state.frame);
    }
    if (choice) choice.value = String(state.frame);
    status.textContent = frames[state.frame].dataset.label;
  };
  const setSeed = n => {if (!validSeed(n)) {seed.value=String(state.seed);return;} state.seed=n;state.frame=n%count;show();};
  const move = difference => {state.frame=(state.frame+difference+count)%count;show();};
  const act = action => {
    if (action==="previous") move(-1);
    else if (action==="next") move(1);
    else if (action==="seed") setSeed((state.seed+1)>>>0);
    else if (action==="seed-back") setSeed((state.seed-1)>>>0);
    else if (action==="reset") setSeed(initial);
  };
  fields.addEventListener("click", event => {
    const button=event.target.closest("button");
    if (!button || !fields.contains(button)) return;
    if (button.dataset.action) act(button.dataset.action);
  });
  root.addEventListener("keydown", event => {
    if (!event.target.closest(".ui-preview-pad")) return;
    const action={ArrowLeft:"previous",ArrowRight:"next",ArrowUp:"seed",ArrowDown:"seed-back"}[event.key];
    if (action) {event.preventDefault();act(action);}
  });
  seed.addEventListener("change", () => setSeed(seed.valueAsNumber));
  const choose = control => {state.frame=Number(control.value);show();};
  if (slider) slider.addEventListener("input", () => choose(slider));
  if (choice) choice.addEventListener("change", () => choose(choice));
  if (spell) {
    const message=q("[data-spell-status]");
    q("[data-export]").addEventListener("click", async () => {
      try {spell.value=await saveText({...state},64);message.textContent="保存済み";}
      catch {message.textContent="保存できません";}
    });
    q("[data-import]").addEventListener("click", async () => {
      try {
        if (spell.value.length>4096) throw Error();
        const restored=await saveState(spell.value,64);
        if (!restored || Object.keys(restored).length!==4 || restored.version!==1 || restored.identity!==identity ||
            !validSeed(restored.seed) || !Number.isInteger(restored.frame) || restored.frame<0 || restored.frame>=count) throw Error();
        state=restored;show();message.textContent="復元済み";
      } catch {message.textContent="復活の呪文が違います";}
    });
  }
  fields.disabled=false;
  show();
}
"""


def preview_html(value, draw, names, *, id):
    from pswlib import parts as partslib  # 🧱 #710: page parts live in pswlib/parts.py
    import pysaiyanweboo as ui
    from pswlib import shared as sharedlib  # #710: shared helpers live in pswlib/shared.py
    from pswlib import sources as sourceslib  # #710: browser modules live in pswlib/sources.py
    from pswlib import forms as formslib  # 📝 #710: form controls and small parts live in pswlib/forms.py

    spec = preview_spec(value, names)
    frames = spec["frames"]
    initial = spec["seed"] % len(frames)
    screen = []
    for i, frame in enumerate(frames):
        name, record = next(iter(frame["screen"].items()))
        screen.append(f'<div data-frame="{i}" data-label="{escape(frame["label"], quote=True)}"'
                      + (" hidden" if i != initial else "") + ">" + draw(name, record) + "</div>")

    def button(action, label):
        return formslib.button(label).replace("<button ", f'<button data-action="{action}" ', 1)

    controls = []
    if spec["direction"]:
        controls.append('<div class="ui-preview-pad" role="group" aria-label="方向キー">' +
                        "".join(button(action, label) for action, label in
                                (("seed", "↑"), ("previous", "←"), ("next", "→"), ("seed-back", "↓"))) + "</div>")
    if spec["buttons"]:
        controls.append('<div class="ui-preview-actions">' +
                        "".join(button(btn["action"], btn["label"]) for btn in spec["buttons"]) + "</div>")
    if spec["slider"] and len(frames) > 1:
        controls.append(partslib.parameter_controls_html([dict(id=id+"-range", label="フレーム", min=0,
                                                        max=len(frames)-1, step=1, value=initial)]))
    if spec["choices"]:
        controls.append(formslib.select(tuple((str(i), f["label"]) for i, f in enumerate(frames)),
                                  id=id+"-choice", label="画面", selected=str(initial)).replace(
                                      "<select ", "<select data-choice ", 1))
    controls.append(f'<label>Seed<input data-seed type="number" min="0" max="{_MAX_SEED}" step="1" value="{spec["seed"]}"></label>')
    controls.append(f'<output data-status aria-live="polite">{escape(frames[initial]["label"])}</output>')
    if spec["spell"]:
        controls.append('<label>復活の呪文<textarea data-spell rows="3" maxlength="4096"></textarea></label>'
                        '<div class="ui-preview-actions">' +
                        formslib.button("保存").replace("<button ", "<button data-export ", 1) +
                        formslib.button("復元").replace("<button ", "<button data-import ", 1) +
                        '</div><output data-spell-status aria-live="polite"></output>')
    html = (f'<section class="ui-preview" id="{id}" data-layout="{spec["layout"]}" data-identity="{spec["identity"]}">'
            '<div class="ui-preview-screen">' + "".join(screen) + '</div><fieldset class="ui-preview-controls" disabled>'
            + "".join(controls) + "</fieldset></section>")
    # Same UI and save codec already used by the other PSWB components.
    source = sourceslib.js_source("records.js") + "\n" + _BIND
    return html + sharedlib.module_script(source + f'\nbindPreview(document.getElementById({json.dumps(id)}));')


def preview_text(value, draw, names):
    spec = preview_spec(value, names)
    frames = spec["frames"]
    lines = [f'Preview ({spec["layout"]}) · Seed {spec["seed"]} · {spec["revision"]}',
             "Static projection: interactive controls require a browser."]
    for i, frame in enumerate(frames):
        name, record = next(iter(frame["screen"].items()))
        lines += [f'[{i}] {frame["label"]}', draw(name, record) or json.dumps(frame["screen"], ensure_ascii=False)]
    return "\n".join(lines)
