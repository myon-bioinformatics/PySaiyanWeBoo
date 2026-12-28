"""Python lab (pylab): the desk a Python module answers as JSON, split out of pysaiyanweboo.py (#710).

``pylab_html`` draws the lab as semantic HTML (``pylab.js`` binds it, ``[data-ui-pylab]``) and checks its configuration: the sources, the
module, the Pyodide folder, the renderer, presets, actions and ``interval_ms``. ``pysaiyanweboo`` does not re-export this name: callers import
it from ``pswlib.pylab``. The shared helpers stay in ``pysaiyanweboo``; ``pylab.css`` and ``pylab.js`` are package data in ``pswlib/assets/``, which ``pysaiyanweboo``
reads into its stylesheets and browser modules, so ``component_parts("pylab")`` still serves them.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from html import escape
from typing import Any

from pysaiyanweboo import _spec_href, script_json

# --- 🐍 Python lab: a Python module that Pyodide runs in a worker answers the page as JSON (Plotly figures, a status, items, knobs, the definition
# text), and the page draws it. One part for every lab of the fleet (FFSS's 🌊 flow lab first); the module is the lab, this is only its desk.
def pylab_html(*, sources: str, module: str, pyodide: str, renderer: str, presets: Sequence[Mapping[str, str]] = (), title: str = "🐍 Python の実験台",
               renderer_options: Mapping | None = None, text_label: str = "📜 定義", item_label: str = "🎯", accept: str = "", interval_ms: int = 1000,
               actions: Sequence[str] = ("run", "step", "reset", "pick", "stimulate", "dims")) -> str:
    """🐍 A Python lab as semantic HTML (pylab.js binds it, ``[data-ui-pylab]``). Pyodide runs ``module`` in a worker beside ``sources`` (the URL of
    a JSON ``{file: text}``, relative to the page; a package's file as ``folder/file``). ``renderer`` names a caller-served ES module whose
    ``renderFigure(root, figure, options)`` export draws each result. ``renderer_options`` is passed unchanged; the caller owns figure
    layout and theme choices. MAKIMONO's delivered Plotly module implements this contract. Every call answers the same JSON::

        {"figures": [Plotly figure, …], "status": str, "details": str, "items": [[value, label], …], "focus": value,
         "knobs": [{"index": int, "label": str, "value": number, "min"?: number, "max"?: number}, …], "text": str}

    📊 an item with a third element (``[value, label, shown]``: what it holds now) gets one display, 🎛 a knob one input; both rows are one
    grid of equal cells (its value or input at the foot of its cell, so one row's fields line up however its names wrap), so a case
    with more tanks or pipes adds cells, not a new layout.

    A knob may opt into a native slider with ``control: "range"``, finite
    inclusive min/max, a positive step and an optional text unit. The entire
    range and its current value must align with that step (at most 10000 steps).
    A slider previews its value while dragging and calls retune only on change;
    the Worker result remains authoritative. Ordinary number inputs are unchanged.

    The module's functions: ``load(text)`` (📜 the definition: a preset, typed, or a file), ``tick(n)`` (⏭; ▶️ every ``interval_ms`` while the lab is
    shown), ``reset()`` 🔄, ``view(dims, focus)`` (🧊 2D / 3D and 🎯 an item; None keeps either), ``retune(index, value)`` 🎛, ``pick(seed)`` 🎲 and
    ``stimulate(item, 1)`` ⚡. A knob's ``min`` / ``max`` (inclusive, optional) become the input's own; a value the module refuses (an error)
    goes back to the one it holds. ``actions`` chooses the buttons (``run``, ``step``, ``reset``, ``pick``, ``stimulate``, ``dims``). Calls go one at a
    time in the order asked; the section is ``aria-busy`` while any waits and gets ``data-pylab-ready`` after a successful load. ``presets``
    are ``{"label", "text"}``; the first is loaded. ``sources=""`` draws the desk only (nothing to run yet: the status says so). ``title=""``
    leaves the heading to the page around it. If initialization, loading, or worker communication fails (or the page is left), the lab stops,
    clears ``data-pylab-ready`` and discards queued operations. The user can apply the current definition to start a new experiment; lost
    operations are not replayed. Stateful controls stay disabled until that load succeeds. Presets and files can prepare
    the definition while stopped. Only applying it starts a new experiment."""
    if not re.fullmatch(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*", module or ""):
        raise ValueError("module is a dotted Python name")
    if not (pyodide.startswith("https://") and pyodide.endswith("/")) or any(c.isspace() for c in pyodide):
        raise ValueError("pyodide is the HTTPS folder of pyodide.mjs, ending in /")
    renderer = _spec_href(renderer)
    if renderer_options is not None and not isinstance(renderer_options, Mapping):
        raise ValueError("renderer_options must be a mapping")
    sources = _spec_href(sources) if sources else ""
    known = ("run", "step", "reset", "pick", "stimulate", "dims")
    if len(set(actions)) != len(actions) or not set(actions) <= set(known):
        raise ValueError(f"actions are distinct ones of {', '.join(known)}")
    if type(interval_ms) is not int or not 100 <= interval_ms <= 60000:
        raise ValueError("interval_ms is an integer from 100 to 60000")
    rows = [dict(p) for p in presets]
    if not all(set(p) == {"label", "text"} and all(isinstance(v, str) for v in p.values()) and p["label"] for p in rows):
        raise ValueError("a preset is {'label': str, 'text': str}")
    config = script_json({"sources": sources, "module": module, "pyodide": pyodide, "renderer": renderer,
                           "renderer_options": dict(renderer_options or {}), "presets": rows,
                           "interval": interval_ms}, allow_nan=False)
    button = {"run": "▶️ 開始", "step": "⏭ 1 進める", "reset": "🔄 初期化", "pick": "🎲 選ぶ", "stimulate": "⚡ 刺激", "dims": "🧊 3D"}
    buttons = "".join(f'<button class="ui-button" type="button" data-pylab-{a}' + (' aria-pressed="false"' if a == "dims" else "")
                      + f' disabled>{button[a]}</button>' for a in known if a in actions)
    seed = ('<label>🎲 seed <input class="ui-input" type="number" value="1" min="0" max="4294967295" step="1" data-pylab-seed></label>'
            if "pick" in actions else "")
    return (f'<section class="ui-panel ui-pylab" data-ui-pylab aria-busy="{"true" if sources else "false"}">'
            f'<script type="application/json" data-pylab-config>{config}</script>' + (f'<h2>{escape(title)}</h2>' if title else "") +
            '<div class="ui-pylab-row">' + (f'<label>📚 <select class="ui-input" data-pylab-preset aria-label="プリセット"></select></label>' if rows else "")
            + f'<label>{escape(item_label)} <select class="ui-input" data-pylab-item aria-label="項目"></select></label>{seed}</div>'
            '<div class="ui-pylab-grid" data-pylab-gauges aria-label="📊"></div><div class="ui-pylab-grid" data-pylab-knobs aria-label="🎛"></div>'
            f'<div class="ui-pylab-row">{buttons}</div>'
            '<noscript><p>⚙️ 動かすには JavaScript と Pyodide が要ります。</p></noscript>'
            '<p class="ui-muted" role="status" aria-live="polite" data-pylab-status>'
            + ("⏳ 🐍 Python（Pyodide）を読み込み中…" if sources else "⏸ 動かす Python がまだない") + '</p>'
            '<div class="ui-pylab-figures" data-pylab-figures></div><pre class="ui-output" data-pylab-details></pre>'
            f'<details><summary>{escape(text_label)}</summary><textarea class="ui-input" rows="12" spellcheck="false" data-pylab-text'
            f' aria-label="{escape(text_label, quote=True)}"></textarea><div class="ui-pylab-row">'
            f'<label>📂 <input class="ui-input" type="file" accept="{escape(accept, quote=True)}" data-pylab-file data-chrome-io="{escape(text_label, quote=True)}"></label>'
            '<button class="ui-button" type="button" data-pylab-load disabled>✅ 適用</button></div></details></section>')
