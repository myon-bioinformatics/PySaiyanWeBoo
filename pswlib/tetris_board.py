"""Python-assembled Tetris-style board replay (no committed .html file).

Responsibility (RFP): no piece, gravity or line-clear rule lives here.
The caller passes one FluidFullSpeedSimulation ``tetris-board/v1`` record
(``tetris_board_ffss.record_playback``). The Canvas draws those frames in
order and, at the end, starts the same record again.
"""

from __future__ import annotations

from collections.abc import Mapping
import json

from pswlib.object_part_colors import _validate_part_scope
from pswlib.shared import _refuse_style_end, script_json
from pswlib.theme import _attr_labels, _attr_text, _design_regions, _game_stage_css, design_label_attrs  # 🎨 #710: themes and presets live in pswlib/theme.py

__all__ = ["tetris_board_html"]

_PHASES = ("spawn", "fall", "lock", "clear")


def _int(value: object, name: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an int >= {minimum}, got {value!r}")
    return value


def _board(value: object, width: int, height: int) -> list[list[int]]:
    if not isinstance(value, list) or len(value) != height:
        raise ValueError(f"board must have {height} rows")
    rows = []
    for row in value:
        if not isinstance(row, list) or len(row) != width:
            raise ValueError(f"each board row must have {width} cells")
        rows.append([_int(cell, "board cell") for cell in row])
    return rows


def _active(value: object, width: int, height: int) -> list[list[int]]:
    if not isinstance(value, list):
        raise ValueError("active must be a list of cells")
    cells = []
    for cell in value:
        if not isinstance(cell, list) or len(cell) != 2:
            raise ValueError("each active cell is [row, column]")
        row, col = _int(cell[0], "active row"), _int(cell[1], "active column")
        if row >= height or col >= width:
            raise ValueError("active cell is outside the board")
        cells.append([row, col])
    return cells


def _replay(trace: Mapping[str, object]) -> dict[str, object]:
    if not isinstance(trace, Mapping) or trace.get("schema") != "tetris-board/v1":
        raise ValueError("trace must be an FFSS tetris-board/v1 mapping")
    width = _int(trace.get("width"), "width", minimum=4)
    height = _int(trace.get("height"), "height", minimum=4)
    frames = trace.get("frames")
    if not isinstance(frames, list) or not frames:
        raise ValueError("trace needs at least one frame")
    replay = []
    for frame in frames:
        if not isinstance(frame, Mapping):
            raise ValueError("each frame must be a mapping")
        phase = frame.get("phase")
        if phase not in _PHASES:
            raise ValueError(f"frame phase must be one of {_PHASES}, got {phase!r}")
        piece = frame.get("piece")
        if not isinstance(piece, str) or not piece:
            raise ValueError("frame piece must be a nonempty string")
        replay.append({
            "board": _board(frame.get("board"), width, height),
            "active": _active(frame.get("active"), width, height),
            "colour": _int(frame.get("colour"), "colour"),
            "piece": piece,
            "phase": phase,
            "occupied": _int(frame.get("occupied"), "occupied"),
            "lines": _int(frame.get("lines"), "lines"),
        })
    if trace.get("conservation_ok") is not True:
        raise ValueError("trace must keep occupied = placed − removed")
    return {
        "width": width,
        "height": height,
        "lines": _int(trace.get("lines_cleared"), "lines_cleared"),
        "frames": replay,
    }


def tetris_board_html(
    *,
    title: str = "Tetris board",
    element_id: str = "tetris-board",
    trace: Mapping[str, object] | None = None,
    design: bool = False,
    show_title: bool = True,
    words: Mapping[str, str] | None = None,
) -> str:
    """Return a fragment that replays one FFSS ``tetris-board/v1`` record.

    Frames are embedded and drawn in order. After the last frame the same
    record starts again. With no trace the board stays empty and Play is off.
    ``title`` is rendered as text and remains the accessible name when
    ``show_title=False`` lets the host supply its own heading. ``words`` may
    override the static play, restart, speed and controls labels as plain text.
    Explicit button labels can include their own emoji; default markup is unchanged.
    ``design`` exposes only closed host layout regions and static labels;
    the existing rendering, event handling and data remain unchanged.
    """
    workspace, workspace_end, head_design, stage_design, control_design = _design_regions(design)
    eid = _validate_part_scope(element_id, "element_id")
    if not isinstance(show_title, bool):
        raise ValueError("show_title must be bool")
    if words is not None and not isinstance(words, Mapping):
        raise ValueError("words must be a mapping")
    words = {} if words is None else words
    say = {"play": "Play / Pause", "restart": "Restart", "speed": "Speed", "controls": "Controls"}
    if words.keys() - say.keys() or not all(isinstance(v, str) and v.strip() for v in words.values()):
        raise ValueError("tetris words are play, restart, speed and controls, each some text")
    say.update(words)
    safe_title = _attr_text(title)
    visible_title = f'<h1 class="tb-title" data-tb-title>{safe_title}</h1>' if show_title else ""
    replay = None if trace is None else _replay(trace)
    replay_json = script_json(replay, ensure_ascii=True, separators=(",", ":"))
    disabled = "" if replay else " disabled"
    width = 8 if replay is None else replay["width"]
    height = 16 if replay is None else replay["height"]

    css = (
        _game_stage_css(eid) +
        f"#{eid} .tb-head{{text-align:center;margin-bottom:12px}}"
        f"#{eid} .tb-title{{font-size:clamp(22px,4vw,30px);margin:0}}"
        f"#{eid} .tb-stage{{width:min(100%,280px);background:var(--panel);"
        "border:1px solid var(--line);border-radius:16px;padding:16px 14px 12px}"
        f"#{eid} canvas{{display:block;width:100%;height:auto;border-radius:10px;"
        "background:#06070c;image-rendering:pixelated}"
        f"#{eid} .tb-read{{text-align:center;margin:12px 0 4px;"
        "font-variant-numeric:tabular-nums;font-size:16px}"
        f"#{eid} .tb-controls{{width:min(100%,280px);display:flex;flex-wrap:wrap;"
        "gap:8px;margin-top:12px;justify-content:center}"
        f"#{eid} button{{background:#141928;color:var(--text);border:1px solid #2b324b;"
        "border-radius:10px;padding:8px 12px;font-size:13px;cursor:pointer;min-height:44px}"
        f"#{eid} button.tb-primary{{background:#183448;border-color:#2f7c9e;color:#dff9ff}}"
        f"#{eid} .tb-speed{{display:flex;align-items:center;gap:6px;font-size:12px;"
        "color:var(--muted);padding:0 6px}"
        f"#{eid} .tb-speed input{{min-height:44px}}"
    )
    if design:
        css += (f"#{eid} [data-ui-design-workspace]{{display:contents}}"
                f"#{eid} .tb-controls{{gap:var(--ui-game-control-gap,8px)}}"
                f"#{eid} .tb-controls button{{padding:var(--ui-game-control-padding,8px) 12px}}"
                f"#{eid} .tb-read{{font-size:var(--ui-game-status-size,16px)}}")
    if not show_title:
        css += f"#{eid} .tb-head:empty{{display:none}}"
    _refuse_style_end(css)
    play_design = design_label_attrs(words.get("play", "▶️ Play / Pause")) if design else ""
    restart_design = design_label_attrs(words.get("restart", "↩️ Restart")) if design else ""
    say = _attr_labels(say)
    script = _SCRIPT.replace("__ELEMENT_ID__", json.dumps(eid))
    canvas_w = width * 16
    canvas_h = height * 16
    return (
        f"<style>{css}</style>"
        f'<section id="{eid}" class="tetris-board" aria-label="{safe_title}">'
        f'<script type="application/json" data-tb-trace>{replay_json}</script>'
        + workspace + f'<header class="tb-head"{head_design}>'
        f'{visible_title}'
        "</header>"
        f'<div class="tb-stage"{stage_design}>'
        f'<canvas data-tb-canvas width="{canvas_w}" height="{canvas_h}"></canvas>'
        '<p class="tb-read" data-tb-read></p>'
        "</div>"
        f'<section class="tb-controls" aria-label="{say["controls"]}"{control_design}>'
        f'<button type="button" class="tb-primary" data-tb-play{disabled}{play_design}>{say["play"]}</button>'
        f'<button type="button" data-tb-restart{disabled}{restart_design}>{say["restart"]}</button>'
        f'<label class="tb-speed">{say["speed"]} '
        '<input type="range" min="1" max="16" value="4" data-tb-speed>'
        "</label></section>" + workspace_end + "</section>"
        f"<script>{script}</script>"
    )


_SCRIPT = r"""
(() => {
  const root = document.getElementById(__ELEMENT_ID__);
  if (!root) return;
  // FFSS frames embedded at build time: the page replays, it never drops a piece.
  const TRACE = JSON.parse(root.querySelector("[data-tb-trace]").textContent);
  const cv = root.querySelector("[data-tb-canvas]");
  const ctx = cv.getContext("2d");
  const read = root.querySelector("[data-tb-read]");
  const playBtn = root.querySelector("[data-tb-play]");
  const restartBtn = root.querySelector("[data-tb-restart]");
  const speedRange = root.querySelector("[data-tb-speed]");
  const COLOURS = ["#06070c", "#6ce5ff", "#f2c14e", "#7dcea0", "#e07a5f", "#9b8cff", "#f29bc1", "#d0d6e4", "#8fd3c8", "#f0a35e"];

  const PHASES = {spawn: "出現", fall: "落下", lock: "固定", clear: "消去"};
  function draw(frame) {
    const w = TRACE.width, h = TRACE.height;
    const cw = cv.width / w, ch = cv.height / h;
    ctx.fillStyle = "#06070c";
    ctx.fillRect(0, 0, cv.width, cv.height);
    for (let r = 0; r < h; r++) {
      for (let c = 0; c < w; c++) {
        const cell = frame.board[r][c];
        if (!cell) continue;
        ctx.fillStyle = COLOURS[cell % COLOURS.length];
        ctx.fillRect(c * cw + 1, r * ch + 1, cw - 2, ch - 2);
      }
    }
    ctx.fillStyle = COLOURS[frame.colour % COLOURS.length] || COLOURS[1];
    for (const [r, c] of frame.active) {
      ctx.fillRect(c * cw + 1, r * ch + 1, cw - 2, ch - 2);
    }
    read.textContent = `${frame.piece} · ${PHASES[frame.phase] || frame.phase} · 占有 ${frame.occupied} · 消去 ${frame.lines}`;
  }

  let rafId = 0;
  let cursor = 0;
  let shown = -1;
  let playing = false;

  function show(index) {
    const frames = TRACE.frames;
    const f = ((index % frames.length) + frames.length) % frames.length;
    draw(frames[f]);
    shown = f;
  }

  function tick() {
    if (!playing) return;
    const frames = TRACE.frames;
    let f = Math.floor(cursor);
    if (f >= frames.length) {
      cursor = 0;
      shown = -1;
      f = 0;
    }
    if (f !== shown) show(f);
    cursor += Number(speedRange.value) / 8;
    rafId = requestAnimationFrame(tick);
  }

  function start() {
    cancelAnimationFrame(rafId);
    playing = true;
    rafId = requestAnimationFrame(tick);
  }

  function pause() {
    playing = false;
    cancelAnimationFrame(rafId);
  }

  if (!TRACE) {
    read.textContent = "記録がありません";
    return;
  }
  show(0);
  playBtn.addEventListener("click", () => { if (playing) pause(); else start(); });
  restartBtn.addEventListener("click", () => { cursor = 0; shown = -1; show(0); start(); });
  const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!reduce) start();
})();
"""
