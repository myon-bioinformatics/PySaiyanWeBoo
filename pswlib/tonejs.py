"""Compose the existing Tone.js player from explicit Python values.

Score planning belongs to Ironmate; synthesis, scheduling and lifecycle
belong to the existing PSWB studio-audio.js module.
"""
from __future__ import annotations

import json
import pysaiyanweboo as ui
from .html import tag, trusted_html

__all__ = ["note", "score", "player_html"]


def note(pitch: str | int | float, duration_us: int, *, start_us: int = 0) -> dict:
    """An explicit note event (Tone.js pitch text or positive finite Hz)."""
    if isinstance(pitch, str):
        ui._spec_text(pitch, "pitch", limit=32, required=True)
        if any(c.isspace() for c in pitch):
            raise ValueError("pitch must not contain whitespace")
    elif type(pitch) not in (int, float) or not 0 < pitch <= 100_000:
        raise ValueError("pitch must be text or positive finite Hz up to 100000")
    start = ui._bounded_int(start_us, "start_us", 0, ui.MEDIA_MAX_US - 1)
    length = ui._bounded_int(duration_us, "duration_us", 1, ui.MEDIA_MAX_US - start)
    return {"note": pitch, "start_us": start, "duration_us": length}


def score(*events: dict) -> list[dict]:
    """Validate the existing monophonic playback contract, not a music planner."""
    if not 1 <= len(events) <= ui.MEDIA_MAX_CLIPS:
        raise ValueError("score needs 1..512 events")
    plan = []
    for event in events:
        if not isinstance(event, dict) or not {"note", "duration_us", "start_us"} <= event.keys():
            raise ValueError("expected a planned note")
        plan.append(note(event["note"], event["duration_us"], start_us=event["start_us"]))
    # The timeline already owns interval validation. Numeric pitches are display
    # labels only here; the original Hz values remain numbers in the player.
    ui.media_audio_track([{**event, "note": str(event["note"])} for event in plan])
    return sorted(plan, key=lambda event: event["start_us"])


def player_html(events, *, id: str, module_base: str, tone_module: str,
                title: str = "Audio", gate_ratio: float = 1,
                oscillator: str = "sine", volume_db: float = -18,
                nonce: str | None = None) -> str:
    """Generate opt-in controls backed by the canonical player, never autoplay.

    Serve the existing PSWB js/studio-audio.js and a trusted local Tone.js
    bundle. No runtime fetching, playing or synthesis occurs in Python.
    Durations are preserved by default (Ironmate may already articulate them).
    """
    key = ui._element_id(id)
    ui._spec_text(title, "title", limit=120, required=True)
    if not isinstance(events, (list, tuple)):
        raise ValueError("expected a list or tuple of note events")
    plan = score(*events)
    if type(gate_ratio) not in (int, float) or not 0 < gate_ratio <= 1:
        raise ValueError("gate_ratio must be in (0, 1]")
    if oscillator not in ("sine", "triangle", "square", "sawtooth"):
        raise ValueError("unsupported oscillator")
    if type(volume_db) not in (int, float) or not -60 <= volume_db <= 0:
        raise ValueError("volume_db must be from -60 to 0")
    if not isinstance(tone_module, str) or not isinstance(module_base, str):
        raise ValueError("module paths must be text")
    ui._require_local_script_path(tone_module, label="tone_module")
    if not tone_module.startswith(("./", "../", "/")):
        tone_module = "./" + tone_module
    payload = json.dumps(plan, ensure_ascii=True, allow_nan=False)
    options = json.dumps({"gateRatio": gate_ratio, "oscillator": oscillator, "volumeDb": volume_db},
                         allow_nan=False)
    source = (ui._shared_module_import(module_base, "studio-audio.js", ("bindPlannedAudio",))
              + f"bindPlannedAudio(document.getElementById({json.dumps(key)}), "
                f"() => import({json.dumps(tone_module)}), {options});\n")
    controls = ('<button type="button" class="ui-button" data-tone-play>Play</button> '
                '<button type="button" class="ui-button" data-tone-stop>Stop</button>'
                '<p class="ui-status" role="status" data-tone-status></p>')
    return (tag("section", trusted_html(ui.card(title=title, trusted_html=controls)),
                attrs={"id": key, "data-tone-plan": payload})
            + ui.module_script(source, nonce=nonce))
