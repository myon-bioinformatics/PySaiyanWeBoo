"""Virtual MIDI pad UI for the music-network Assignment / Plan surface.

PSWB owns the pad grid, event capture, compressed timeline stills, and optional
Tone playback wiring. Pad→MIDI resolve stays with SciSeqInfSuites
``resolve_assignment_plan`` (injected). Ontology identities stay in Aoi.
No new tracked ``.js`` / ``.css`` files — markup and behavior are assembled here.
Physical MIDI devices are optional peers; this surface is virtual pads only.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from html import escape
from typing import Any

import pysaiyanweboo as ui
from pswlib.html import tag, trusted_html

BANK_SIZE = 16
MAX_BUTTONS = 1024
MAX_EVENTS = 256
DEFAULT_STEP_US = 250_000

__all__ = [
    "BANK_SIZE",
    "MAX_BUTTONS",
    "default_pad_assignments",
    "music_pad_html",
    "render_music_pad_page",
    "timeline_density",
]


def _midi_spelling(midi: int) -> str:
    names = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
    if type(midi) is not int or not 0 <= midi <= 127:
        raise ValueError("midi must be an integer from 0 to 127")
    return names[midi % 12] + str(midi // 12 - 1)


def default_pad_assignments(
    *,
    count: int = BANK_SIZE,
    root_midi: int = 60,
    bank: int = 0,
    voice: str = "piano",
    midi_note_name: Callable[[int], str] | None = None,
) -> list[dict[str, Any]]:
    """Sparse Assignment rows for one bank of virtual pads (default 16)."""
    if type(count) is not int or not 1 <= count <= BANK_SIZE:
        raise ValueError(f"count must be 1..{BANK_SIZE}")
    if type(bank) is not int or not 0 <= bank < MAX_BUTTONS // BANK_SIZE:
        raise ValueError("bank out of range")
    if type(root_midi) is not int or not 0 <= root_midi <= 127 - (count - 1):
        raise ValueError("root_midi leaves the MIDI range")
    spell = midi_note_name or _midi_spelling
    out = []
    for i in range(count):
        midi = root_midi + i
        button = bank * BANK_SIZE + i
        out.append({
            "button": button,
            "midi": midi,
            "channel": 0,
            "voice": voice,
            "note": spell(midi),
        })
    return out


def timeline_density(events: Sequence[dict[str, Any]], *, bins: int = 32) -> list[int]:
    """Compressed timeline: hit counts per equal time bin (still bars, not a DAW)."""
    if type(bins) is not int or not 1 <= bins <= 256:
        raise ValueError("bins must be 1..256")
    if not isinstance(events, (list, tuple)):
        raise ValueError("events must be a sequence")
    if not events:
        return [0] * bins
    ends = []
    for ev in events:
        start = ev.get("start_us")
        duration = ev.get("duration_us")
        if type(start) is not int or type(duration) is not int or duration < 1:
            raise ValueError("each event needs int start_us and positive duration_us")
        ends.append(start + duration)
    span = max(ends)
    if span <= 0:
        return [0] * bins
    counts = [0] * bins
    for ev in events:
        start = ev["start_us"]
        end = start + ev["duration_us"]
        lo = min(bins - 1, (start * bins) // span)
        hi = min(bins, max(lo + 1, (end * bins + span - 1) // span))
        for i in range(lo, hi):
            counts[i] += 1
    return counts


def _validate_assignments(assignments: Sequence[Mapping], *, midi_note_name) -> list[dict[str, Any]]:
    if not isinstance(assignments, (list, tuple)) or not 1 <= len(assignments) <= MAX_BUTTONS:
        raise ValueError(f"provide 1..{MAX_BUTTONS} assignments")
    seen = set()
    cleaned = []
    spell = midi_note_name or _midi_spelling
    for row in assignments:
        if not isinstance(row, Mapping):
            raise ValueError("assignment must be a mapping")
        button, midi = row.get("button"), row.get("midi")
        if type(button) is not int or not 0 <= button < MAX_BUTTONS:
            raise ValueError("button must be an int in 0..1023")
        if button in seen:
            raise ValueError(f"duplicate button: {button}")
        seen.add(button)
        if type(midi) is not int or not 0 <= midi <= 127:
            raise ValueError("midi must be 0..127")
        channel = row.get("channel", 0)
        if type(channel) is not int or not 0 <= channel <= 15:
            raise ValueError("channel must be 0..15")
        voice = row.get("voice", "piano")
        if not isinstance(voice, str) or not voice or len(voice) > 64:
            raise ValueError("voice must be short non-empty text")
        note = row.get("note") or spell(midi)
        if not isinstance(note, str) or not note or len(note) > 8:
            raise ValueError("note spelling invalid")
        cleaned.append({"button": button, "midi": midi, "channel": channel, "voice": voice, "note": note})
    return cleaned


def music_pad_html(
    assignments: Sequence[dict[str, Any]],
    *,
    resolve_plan: Callable[..., list],
    id: str = "music-pad",
    bank: int = 0,
    step_us: int = DEFAULT_STEP_US,
    title: str = "Virtual MIDI pad",
    midi_note_name: Callable[[int], str] | None = None,
) -> str:
    """Pad bank + compressed timeline + plan export. ``resolve_plan`` is SSIS."""
    if not callable(resolve_plan):
        raise ValueError("resolve_plan must be callable (SSIS resolve_assignment_plan)")
    key = ui._element_id(id)
    ui._spec_text(title, "title", limit=120, required=True)
    if type(bank) is not int or not 0 <= bank < MAX_BUTTONS // BANK_SIZE:
        raise ValueError("bank out of range")
    if type(step_us) is not int or not 1_000 <= step_us <= 2_000_000:
        raise ValueError("step_us out of range")
    rows = _validate_assignments(assignments, midi_note_name=midi_note_name)
    # Smoke the resolve contract on an empty-safe single-step fixture.
    demo_events = [{"ref": rows[0]["button"], "start_us": 0, "duration_us": step_us, "velocity": 0.8}]
    resolved = resolve_plan(rows, demo_events)
    if not isinstance(resolved, list) or not resolved or resolved[0].get("midi") != rows[0]["midi"]:
        raise ValueError("resolve_plan must return note_plan-shaped rows for assignments")

    payload = json.dumps({
        "assignments": rows,
        "bank": bank,
        "bank_size": BANK_SIZE,
        "max_buttons": MAX_BUTTONS,
        "step_us": step_us,
        "max_events": MAX_EVENTS,
    }, ensure_ascii=False, separators=(",", ":"))

    pad_buttons = []
    base = bank * BANK_SIZE
    by_button = {r["button"]: r for r in rows}
    for i in range(BANK_SIZE):
        button = base + i
        assigned = by_button.get(button)
        label = assigned["note"] if assigned else "—"
        disabled = "" if assigned else " disabled"
        pad_buttons.append(
            f'<button type="button" class="ui-button ui-music-pad-key" data-pad="{button}"'
            f' aria-label="Pad {button} {label}"{disabled}>{label}<small>{button}</small></button>'
        )

    controls = (
        f'<h2>{escape(title)}</h2>'
        '<p class="ui-muted">Virtual pads only (MIDI Assignment). Physical devices stay optional peers.</p>'
        f'<div class="ui-music-pad-bank" role="group" aria-label="Pad bank {bank}">'
        + "".join(pad_buttons) + "</div>"
        '<div class="ui-studio-row">'
        '<button type="button" class="ui-button" data-pad-undo>Undo</button>'
        '<button type="button" class="ui-button" data-pad-clear>Clear</button>'
        '<button type="button" class="ui-button" data-pad-export>Export plan JSON</button>'
        "</div>"
        '<div class="ui-music-pad-timeline" data-pad-timeline role="img" aria-label="Compressed timeline"></div>'
        '<pre class="ui-output" data-pad-plan aria-live="polite"></pre>'
        '<p class="ui-status" role="status" data-pad-status></p>'
    )

    css = """
    .ui-music-pad{max-width:40rem;margin:0 auto;padding:var(--ui-space);background:var(--ui-panel);
      border:1px solid var(--ui-border);border-radius:var(--ui-radius);color:var(--ui-fg)}
    .ui-music-pad-bank{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:12px 0}
    .ui-music-pad-key{min-height:56px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px}
    .ui-music-pad-key small{font-size:.7rem;opacity:.7}
    .ui-music-pad-key[aria-pressed="true"]{outline:2px solid var(--ui-accent);outline-offset:-2px}
    .ui-music-pad-timeline{display:grid;grid-template-columns:repeat(32,minmax(0,1fr));gap:2px;min-height:28px;
      margin:12px 0;padding:4px;border:1px solid var(--ui-border);border-radius:var(--ui-radius);background:var(--ui-bg)}
    .ui-music-pad-timeline span{display:block;min-height:20px;border-radius:2px;background:color-mix(in srgb,var(--ui-accent) 15%,transparent)}
    .ui-music-pad-timeline span[data-n="1"]{background:color-mix(in srgb,var(--ui-accent) 35%,transparent)}
    .ui-music-pad-timeline span[data-n="2"]{background:color-mix(in srgb,var(--ui-accent) 55%,transparent)}
    .ui-music-pad-timeline span[data-n="3"]{background:color-mix(in srgb,var(--ui-accent) 75%,transparent)}
    .ui-music-pad-timeline span[data-n="4"],.ui-music-pad-timeline span[data-n="5"],
    .ui-music-pad-timeline span[data-n="6"],.ui-music-pad-timeline span[data-n="7"],
    .ui-music-pad-timeline span[data-n="8"]{background:var(--ui-accent)}
    """

    script = f"""
    (() => {{
      const root = document.getElementById({json.dumps(key)});
      if (!root || root.dataset.padBound) return;
      root.dataset.padBound = "1";
      const cfg = JSON.parse(root.dataset.padConfig);
      const byButton = Object.fromEntries(cfg.assignments.map(a => [a.button, a]));
      const events = [];
      const status = root.querySelector("[data-pad-status]");
      const planOut = root.querySelector("[data-pad-plan]");
      const timeline = root.querySelector("[data-pad-timeline]");
      const say = (t) => {{ status.textContent = t; }};

      function density(list) {{
        const bins = 32;
        if (!list.length) return Array(bins).fill(0);
        const span = Math.max(...list.map(e => e.start_us + e.duration_us));
        const counts = Array(bins).fill(0);
        for (const e of list) {{
          const lo = Math.min(bins - 1, Math.floor(e.start_us * bins / span));
          const hi = Math.min(bins, Math.max(lo + 1, Math.ceil((e.start_us + e.duration_us) * bins / span)));
          for (let i = lo; i < hi; i++) counts[i]++;
        }}
        return counts;
      }}

      function paint() {{
        timeline.replaceChildren(...density(events).map(n => {{
          const s = document.createElement("span");
          s.dataset.n = String(Math.min(8, n));
          s.title = n + " hit(s)";
          return s;
        }}));
        const plan = events.map(e => {{
          const a = byButton[e.ref];
          return {{note: a.note, midi: a.midi, start_us: e.start_us, duration_us: e.duration_us,
                   channel: a.channel, voice: a.voice, ref: e.ref, velocity: e.velocity}};
        }});
        planOut.textContent = JSON.stringify(plan, null, 2);
        root.dataset.padEvents = String(events.length);
        say(events.length ? (events.length + " event(s)") : "Tap pads to record");
      }}

      root.querySelectorAll("[data-pad]").forEach(btn => {{
        btn.addEventListener("pointerdown", () => {{
          if (btn.disabled) return;
          if (events.length >= cfg.max_events) {{ say("Event limit reached"); return; }}
          const ref = Number(btn.dataset.pad);
          const start_us = events.length ? events[events.length - 1].start_us + cfg.step_us : 0;
          events.push({{ref, start_us, duration_us: cfg.step_us, velocity: 0.85}});
          btn.setAttribute("aria-pressed", "true");
          setTimeout(() => btn.setAttribute("aria-pressed", "false"), 120);
          paint();
        }});
      }});
      root.querySelector("[data-pad-undo]").onclick = () => {{ events.pop(); paint(); }};
      root.querySelector("[data-pad-clear]").onclick = () => {{ events.length = 0; paint(); }};
      root.querySelector("[data-pad-export]").onclick = async () => {{
        const text = planOut.textContent || "[]";
        try {{
          await navigator.clipboard.writeText(text);
          say("Plan copied");
        }} catch (e) {{ say("Copy unavailable — select the JSON below"); }}
      }};
      paint();
    }})();
    """

    if re.search(r"</style(?=[\s/>])", css, re.IGNORECASE):
        raise ValueError("CSS must not contain a style end tag")
    section = tag(
        "section",
        trusted_html(controls),
        attrs={
            "id": key,
            "class": "ui-music-pad lab",
            "data-pad-config": payload,
        },
    )
    return trusted_html(f"<style>{css}</style>") + section + trusted_html(ui.module_script(script))


def render_music_pad_page(
    *,
    resolve_plan: Callable[..., list],
    assignments: Sequence[dict[str, Any]] | None = None,
    theme: str = "github-like",
    title: str = "Virtual MIDI pad",
    bank: int = 0,
    midi_note_name: Callable[[int], str] | None = None,
) -> str:
    """Full document wrapping ``music_pad_html`` (no new public gallery card required)."""
    rows = list(assignments) if assignments is not None else default_pad_assignments(
        bank=bank, midi_note_name=midi_note_name)
    body = music_pad_html(
        rows,
        resolve_plan=resolve_plan,
        title=title,
        bank=bank,
        midi_note_name=midi_note_name,
    )
    return ui.render_document(
        title=title,
        theme=theme,
        trusted_html=body,
        css=ui.core_css(theme),
    )
