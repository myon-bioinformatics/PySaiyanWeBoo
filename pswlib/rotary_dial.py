"""☎️ Rotary dial: a finger-hole dial with a stopper, as a reusable sensory input part.

This is the classic telephone dial as a *virtual tool*, not a telephone: put a
finger (pointer) in a symbol's hole, drag clockwise until the plate approaches
the stopper, and let go — the plate springs back to rest and only then is the
symbol committed to the value. Releasing early, or cancelling the drag,
commits nothing and restores the resting plate, so a coarse grab can never
half-enter a symbol. Nothing here dials, calls, or leaves the page; the host
receives a ``ui-rotary-dial`` event (detail ``{symbol, value}``) per commit.

Shape, state, input and rendering stay separate so the same part can sit on a
phone/PC page today and in an AR workspace later, where a hand grab supplies
the same coarse angles a pointer supplies here:

- shape: ``rotary_hole_angle`` / ``rotary_travel`` place the holes and the
  stopper (degrees clockwise from the top; no strict coordinates are needed
  from the hand, only "in this hole" and "turned to the stopper");
- state: :class:`RotaryDial` is the pure commit/cancel/restore logic, and
  the text fallback (typing, backspace, clear) edits that same value, so a
  precise text command and a coarse drag can never disagree;
- input: pointer drag on a hole, keyboard Enter/Space on a focused hole, or
  the text field — all three commit through the one state;
- rendering: :func:`rotary_dial_html` draws a plate whose rotation is a
  CSS transform, returning with a transition on release.

The existing ``dial_html`` in ``pswlib.controls`` is a different part: a
value dial over a range input. This one commits discrete symbols, one
stopper trip at a time, and is reusable for any symbol set (digits by
default, or e.g. ``"ABCDEF"`` for another virtual tool).
"""
from __future__ import annotations

import math
import re
from html import escape
from typing import Mapping

from pswlib.shared import classic_script, script_json

__all__ = [
    "RotaryDial",
    "rotary_clamp_rotation",
    "rotary_dial_html",
    "rotary_hole_angle",
    "rotary_pointer_delta",
    "rotary_symbol_at_angle",
    "rotary_travel",
]

# ☎️ Geometry in degrees clockwise from the top of the plate. The stopper
# sits at the lower right; the first symbol's hole is one short trip away
# from it and each later symbol is one step farther, so later symbols take
# the longer turn (and the longer spring return), as on the real dial.
STOPPER_ANGLE = 140.0
_FIRST_TRAVEL = 36.0
_STEP = 26.0
STOPPER_TOLERANCE = 6.0

_WORDS = {
    "label": "☎️ Rotary dial",
    "hint": "Drag a hole clockwise to the stopper, then release to enter it. Nothing is dialled.",
    "value": "Entered",
    "empty": "Nothing entered yet.",
    "committed": "Entered {symbol}: {value}",
    "cancelled": "Released before the stopper; nothing entered.",
    "backspace": "⌫ Delete last",
    "clear": "🧹 Clear",
    "hole": "Hole {symbol}",
}
_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\Z")


def _check_symbols(symbols: str) -> str:
    if not isinstance(symbols, str) or not 2 <= len(symbols) <= 12 \
            or len(set(symbols)) != len(symbols) \
            or any(symbol.isspace() or symbol in "<>&\"'" for symbol in symbols):
        raise ValueError("rotary dial symbols are 2-12 unique visible characters")
    return symbols


def _check_symbol(symbol: str, symbols: str) -> str:
    if not isinstance(symbol, str) or len(symbol) != 1 or symbol not in symbols:
        raise ValueError(f"a rotary dial symbol is one of {symbols!r}")
    return symbol


def _check_angle(angle: float, what: str) -> float:
    if type(angle) not in (int, float) or not math.isfinite(angle):
        raise ValueError(f"a rotary dial {what} is a finite number of degrees")
    return float(angle)


def rotary_travel(symbol: str, symbols: str = "1234567890") -> float:
    """Degrees the plate turns clockwise from ``symbol``'s hole to the stopper."""
    _check_symbols(symbols)
    return _FIRST_TRAVEL + _STEP * symbols.index(_check_symbol(symbol, symbols))


def rotary_hole_angle(symbol: str, symbols: str = "1234567890") -> float:
    """Resting angle of ``symbol``'s hole, degrees clockwise from the top."""
    return STOPPER_ANGLE - rotary_travel(symbol, symbols)


def rotary_clamp_rotation(symbol: str, rotation: float, symbols: str = "1234567890") -> float:
    """A drag rotation clamped to the plate's travel: never backwards, never past the stopper."""
    return min(max(_check_angle(rotation, "rotation"), 0.0), rotary_travel(symbol, symbols))


def rotary_pointer_delta(start_angle: float, current_angle: float) -> float:
    """Clockwise degrees turned from ``start_angle`` to ``current_angle`` (shortest signed turn).

    Use successive angle samples (not the initial angle of a whole gesture),
    feeding each delta to :meth:`RotaryDial.drag_by` before the next sample.
    The cumulative rotation can then pass 180 degrees without reversing.
    """
    delta = (_check_angle(current_angle, "angle") - _check_angle(start_angle, "angle")) % 360.0
    return delta - 360.0 if delta > 180.0 else delta


def rotary_symbol_at_angle(angle: float, symbols: str = "1234567890") -> str | None:
    """The symbol whose hole is nearest ``angle`` (within half a step), else ``None``.

    This is the coarse "finger in a hole" pick: exact coordinates are not
    required, only landing nearer one hole than any other.
    """
    _check_symbols(symbols)
    angle = _check_angle(angle, "angle")
    nearest = min(symbols, key=lambda s: abs(rotary_pointer_delta(rotary_hole_angle(s, symbols), angle)))
    if abs(rotary_pointer_delta(rotary_hole_angle(nearest, symbols), angle)) <= _STEP / 2:
        return nearest
    return None


class RotaryDial:
    """Pure dial state: one committed ``value``, at most one drag in flight.

    ``begin`` grabs a hole, ``drag_to``/``drag_by`` turn the plate (clamped
    at the stopper), ``release`` commits the symbol only if the plate
    reached the stopper and always returns the plate to rest, and
    ``cancel`` restores the resting plate committing nothing. ``type_text``,
    ``backspace`` and ``clear`` are the precise text path over the same
    ``value``.
    """

    def __init__(self, symbols: str = "1234567890", value: str = "") -> None:
        self.symbols = _check_symbols(symbols)
        self.value = self._check_value(value)
        self.active: str | None = None
        self.rotation = 0.0

    def _check_value(self, value: str) -> str:
        if not isinstance(value, str) or any(symbol not in self.symbols for symbol in value):
            raise ValueError(f"a rotary dial value is made of {self.symbols!r}")
        return value

    @property
    def at_stopper(self) -> bool:
        return self.active is not None \
            and self.rotation >= rotary_travel(self.active, self.symbols) - STOPPER_TOLERANCE

    def begin(self, symbol: str) -> None:
        """Grab ``symbol``'s hole; grabbing another hole restarts the drag from rest."""
        self.active = _check_symbol(symbol, self.symbols)
        self.rotation = 0.0

    def drag_to(self, rotation: float) -> float:
        """Turn the plate to ``rotation`` degrees (clamped); returns the clamped rotation."""
        if self.active is None:
            raise ValueError("a rotary dial drag begins in a hole first")
        self.rotation = rotary_clamp_rotation(self.active, rotation, self.symbols)
        return self.rotation

    def drag_by(self, delta: float) -> float:
        return self.drag_to(self.rotation + _check_angle(delta, "rotation"))

    def release(self) -> str | None:
        """Let go: commit within six degrees of the stopper, otherwise return ``None``.

        Either way the plate returns to rest (``active`` cleared,
        ``rotation`` 0), ready for the next grab.
        """
        symbol = self.active if self.at_stopper else None
        self.active, self.rotation = None, 0.0
        if symbol is not None:
            self.value += symbol
        return symbol

    def cancel(self) -> None:
        """Abandon the drag: plate back to rest, committed value untouched."""
        self.active, self.rotation = None, 0.0

    def type_text(self, text: str) -> str:
        """Precise text entry over the same value; refuses symbols the dial does not have."""
        self.value += self._check_value(text)
        return self.value

    def set_value(self, value: str) -> str:
        self.value = self._check_value(value)
        return self.value

    def backspace(self) -> str:
        self.value = self.value[:-1]
        return self.value

    def clear(self) -> str:
        self.value = ""
        return self.value


_CSS = """
.ui-rotary-dial{display:grid;justify-items:center;gap:.5rem;width:min(100%,20rem);max-width:100%;min-width:0}
.ui-rotary-dial-plate{position:relative;width:min(100%,17rem);aspect-ratio:1;border-radius:50%;
  border:2px solid #515760;background:#222831;max-width:100%;box-sizing:border-box}
.ui-rotary-dial-rotor{position:absolute;inset:0;border-radius:50%;transition:transform .24s ease-out}
.ui-rotary-dial-rotor[data-dragging]{transition:none}
.ui-rotary-dial-hole{position:absolute;width:17%;aspect-ratio:1;border-radius:50%;padding:0;
  transform:translate(-50%,-50%);font:inherit;cursor:grab;touch-action:none;user-select:none;
  background:#f5f5f5;color:#15191f;border:2px solid #9ca3af}
.ui-rotary-dial-hole:active{cursor:grabbing}
.ui-rotary-dial-stopper{position:absolute;width:9%;aspect-ratio:1;border-radius:50%;
  background:#f9bb48;transform:translate(-50%,-50%);pointer-events:none}
.ui-rotary-dial-plate[data-rotary-ready] .ui-rotary-dial-stopper{background:#7cda91;outline:3px solid #f5f5f5;outline-offset:1px}
.ui-rotary-dial-row{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center;margin-top:.5rem}
.ui-rotary-dial-row button{min-height:44px;touch-action:manipulation}
.ui-rotary-dial-row input{max-width:100%;min-width:0;box-sizing:border-box}
.ui-rotary-dial-row label{min-width:0;max-width:100%}
.ui-rotary-dial-status{margin:0}
@media (prefers-reduced-motion:reduce){.ui-rotary-dial-rotor{transition:none}}
"""

_SCRIPT = """
(() => {
  const root = document.getElementById(%(id)s);
  if (!root || root.dataset.rotaryDialBound) return;
  root.dataset.rotaryDialBound = "1";
  const words = %(words)s, travels = %(travels)s;
  const plate = root.querySelector(".ui-rotary-dial-plate"),
        rotor = root.querySelector("[data-rotary-rotor]"),
        field = root.querySelector("[data-rotary-value]"),
        status = root.querySelector("[data-rotary-status]");
  let active = null, pointer = null, rotation = 0, previousAngle = null;
  const ready = () => active !== null && previousAngle !== null && rotation >= travels[active] - %(tolerance)s;
  const say = text => { status.textContent = text; };
  const paint = () => { rotor.style.transform = "rotate(" + rotation + "deg)"; };
  const commit = symbol => {
    field.value += symbol;
    say(words.committed.replace("{symbol}", symbol).replace("{value}", field.value));
    root.dispatchEvent(new CustomEvent("ui-rotary-dial",
      {bubbles: true, detail: {symbol: symbol, value: field.value}}));
  };
  const settle = () => {  // plate springs back to rest, committed or not
    active = null; pointer = null; previousAngle = null; rotation = 0;
    delete plate.dataset.rotaryReady; delete rotor.dataset.dragging; paint();
  };
  const angleOf = event => {
    const r = plate.getBoundingClientRect();
    const x = event.clientX - (r.left + r.width / 2),
          y = (r.top + r.height / 2) - event.clientY;
    // Jumping through the hub cannot reveal an angular turn. Resume at a new sample.
    return Math.hypot(x, y) < r.width * .13 ? null : Math.atan2(x, y) * 180 / Math.PI;
  };
  const sample = event => {
    if (pointer !== event.pointerId) return;
    const angle = angleOf(event);
    if (angle !== null && previousAngle !== null) {
      let delta = (angle - previousAngle) %% 360;
      if (delta > 180) delta -= 360; if (delta <= -180) delta += 360;
      rotation = Math.min(Math.max(rotation + delta, 0), travels[active]);
    }
    previousAngle = angle;
    plate.toggleAttribute("data-rotary-ready", ready());
    paint();
  };
  const finish = (event, accept) => {
    if (pointer !== event.pointerId) return;
    if (accept) sample(event);
    const symbol = active, reached = accept && ready();
    settle();
    if (reached) commit(symbol); else say(words.cancelled);
  };
  for (const hole of root.querySelectorAll("[data-rotary-hole]")) {
    const symbol = hole.dataset.rotaryHole;
    hole.addEventListener("pointerdown", event => {
      if (event.button || pointer !== null || rotor.getAnimations().some(a => a.playState === "running")) return;
      hole.focus({preventScroll: true}); hole.setPointerCapture(event.pointerId);
      active = symbol; pointer = event.pointerId; rotation = 0;
      previousAngle = angleOf(event); rotor.dataset.dragging = ""; paint();
    });
    hole.addEventListener("pointermove", sample);
    hole.addEventListener("pointerup", event => finish(event, true));
    hole.addEventListener("pointercancel", event => finish(event, false));
    hole.addEventListener("lostpointercapture", event => finish(event, false));
    // Keyboard path: Enter/Space on a focused hole is a click with no pointer.
    hole.addEventListener("click", event => { if (event.detail === 0 && pointer === null) commit(symbol); });
  }
  field.addEventListener("input", () => {
    const kept = [...field.value].filter(ch => ch in travels).join("");
    if (kept !== field.value) field.value = kept;
    say(kept ? words.committed.replace("{symbol}", kept.slice(-1)).replace("{value}", kept)
             : words.empty);
  });
  // A touch tap can lose its synthesized click immediately after a captured drag.
  // Complete the native pointer gesture once; mouse and keyboard retain native click.
  const action = (button, apply) => {
    let tap = null, applied = false;
    button.addEventListener("pointerdown", event => {
      applied = false;
      tap = event.pointerType === "touch" && event.isPrimary && !event.button
        ? {id: event.pointerId, x: event.clientX, y: event.clientY} : null;
    });
    button.addEventListener("pointercancel", event => {
      if (tap?.id === event.pointerId) tap = null;
    });
    button.addEventListener("pointerup", event => {
      if (tap?.id !== event.pointerId) return;
      const start = tap; tap = null;
      if (Math.hypot(event.clientX - start.x, event.clientY - start.y) > 12 ||
          !button.contains(document.elementFromPoint(event.clientX, event.clientY))) return;
      applied = true; apply();
    });
    button.addEventListener("click", event => {
      if (event.detail !== 0 && applied) { applied = false; return; }
      apply();
    });
  };
  action(root.querySelector("[data-rotary-backspace]"), () => {
    field.value = field.value.slice(0, -1);
    say(field.value || words.empty);
  });
  action(root.querySelector("[data-rotary-clear]"), () => {
    field.value = ""; say(words.empty);
  });
})();
"""


def _place(angle: float, radius: float) -> tuple[float, float]:
    """Plate-relative % coordinates for ``angle`` (clockwise from top) at ``radius`` %."""
    radians = math.radians(angle)
    return 50 + radius * math.sin(radians), 50 - radius * math.cos(radians)


def rotary_dial_html(*, element_id: str = "rotary-dial", symbols: str = "1234567890",
                     value: str = "", words: Mapping[str, str] | None = None,
                     include_style: bool = True) -> str:
    """☎️ A finger-hole rotary dial committing symbols into a text field; it never dials.

    Drag a hole clockwise to the stopper and release to commit that symbol
    (the plate springs back); releasing early or cancelling commits
    nothing. A focused hole commits with Enter/Space, and the text field,
    backspace and clear buttons edit the same value precisely. Each commit
    fires a bubbling ``ui-rotary-dial`` event with ``detail {symbol,
    value}`` on the root. ``words`` overrides any label/status text;
    unknown keys are refused so a typo cannot silently keep the default.
    A retained multi-dial document can emit the identical sheet once: only
    subsequent instances set ``include_style=False``. Standalone instances
    include the sheet by default.
    """
    if type(include_style) is not bool:
        raise ValueError("include_style must be bool")
    if not isinstance(element_id, str) or not _ID.fullmatch(element_id):
        raise ValueError("rotary dial element_id is a plain HTML id")
    dial = RotaryDial(symbols, value)   # validates symbols and value together
    merged = dict(_WORDS)
    if words is not None:
        if not isinstance(words, Mapping) or not set(words) <= set(_WORDS) \
                or not all(isinstance(text, str) and text.strip() for text in words.values()):
            raise ValueError("rotary dial words override known non-empty texts")
        merged.update(words)
    holes = []
    for symbol in dial.symbols:
        x, y = _place(rotary_hole_angle(symbol, dial.symbols), 38)
        label = escape(merged["hole"].replace("{symbol}", symbol), quote=True)
        holes.append(
            f'<button type="button" class="ui-rotary-dial-hole" data-rotary-hole="{escape(symbol, quote=True)}"'
            f' style="left:{x:.2f}%;top:{y:.2f}%" aria-label="{label}">{escape(symbol)}</button>')
    stop_x, stop_y = _place(STOPPER_ANGLE, 38)
    script = _SCRIPT % {
        "id": script_json(element_id),
        "words": script_json(merged),
        "travels": script_json({s: rotary_travel(s, dial.symbols) for s in dial.symbols}),
        "tolerance": STOPPER_TOLERANCE,
    }
    key = escape(element_id, quote=True)
    style = f"<style>{_CSS}</style>" if include_style else ""
    return (
        f'<section class="ui-rotary-dial" id="{key}" aria-label="{escape(merged["label"], quote=True)}">'
        f"{style}"
        f'<div class="ui-rotary-dial-plate" role="group" aria-label="{escape(merged["hint"], quote=True)}">'
        f'<div class="ui-rotary-dial-rotor" data-rotary-rotor>{"".join(holes)}</div>'
        f'<span class="ui-rotary-dial-stopper" aria-hidden="true"'
        f' style="left:{stop_x:.2f}%;top:{stop_y:.2f}%"></span></div>'
        f'<div class="ui-rotary-dial-row">'
        f'<label>{escape(merged["value"])} '
        f'<input type="text" inputmode="{'numeric' if dial.symbols.isdecimal() else 'text'}" autocomplete="off" data-rotary-value'
        f' value="{escape(dial.value, quote=True)}"></label>'
        f'<button type="button" class="ui-button" data-rotary-backspace>{escape(merged["backspace"])}</button>'
        f'<button type="button" class="ui-button" data-rotary-clear>{escape(merged["clear"])}</button></div>'
        f'<p class="ui-rotary-dial-status" role="status" aria-live="polite" data-rotary-status>'
        f'{escape(dial.value or merged["empty"])}</p></section>'
        + classic_script(script)
    )
