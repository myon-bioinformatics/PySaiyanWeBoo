"""Play studio and zoned timeline: the counter garden, the irony quest and dated events in named zones, split out of pysaiyanweboo.py (#710).

``play_random``, ``counter_garden`` and ``irony_round`` are the Play studio's rules (``play.js`` must agree); ``timeline_events`` and
``timeline_wall_to_utc`` order events by UTC instant and convert a local wall time in an IANA zone (``timeline.js`` must agree).
``play_document`` and ``timeline_document`` build ``examples/play-studio.html`` and ``examples/timeline.html``. ``pysaiyanweboo`` does not
re-export these names: callers import them from ``pswlib.play``. The shared helpers stay in ``pysaiyanweboo``. ``IRONY_CARDS`` lives here, and the browser modules ``play.js``, ``timeline.js`` and
``studio-audio.js`` are package data in ``pswlib/assets/`` (``sfx.js`` too); ``pysaiyanweboo`` reads them while it builds its ``_JS`` table at import,
so it needs ``pswlib`` beside it. This module imports ``pysaiyanweboo`` inside its functions.
"""
from __future__ import annotations

import re
from html import escape
from typing import Any

# Successor tools: portable, versioned replay data; no storage or network in the models.
PLAY_SCHEMA = "pswb-play/1"
IRONY_CARDS = (
    ("会議を減らす会議を開いた。", "会議が一つ増えた", "議事録が短くなった", "時計を見た", "目的と手段が逆になっています。"),
    ("自動化の進捗報告を毎日手入力する。", "自動化の管理が手作業", "入力欄が青い", "報告が朝にある", "自動化と手作業の対比です。"),
    ("集中時間を守るため、五分おきに確認する。", "確認が集中を壊す", "五分は三百秒", "確認は質問である", "守ろうとする行動が目的を妨げています。"),
    ("簡単な申請のために、説明書が三冊ある。", "簡単さに複雑な準備が要る", "本にページがある", "申請には名前を書く", "簡単という説明と実際の負担が食い違います。"),
    ("節約の成果を祝って、予算を使い切った。", "お祝いが節約を帳消しにする", "予算は数字で表す", "お祝いで拍手する", "成果を祝う手段が成果を消しています。"),
    ("自由な発想の提出形式は厳密に一種類。", "自由を求めながら形を縛る", "形式には名前がある", "提出には締切がある", "自由と制約の対比です。"),
)


GARDEN_GLYPHS = ("🌱", "🌷", "🌳", "🍄", "🌻", "🪨")
GARDEN_REWARDS = ("⭐", "🎵", "🎨", "🏆", "🌈", "💎", "🚀", "👑")


def play_random(state: int) -> int:
    """xorshift32 word, identical in Python and JS; zero is mapped to a fixed nonzero state."""
    x = state or 0x6D2B79F5
    x ^= (x << 13) & 0xFFFFFFFF
    x ^= x >> 17
    x ^= (x << 5) & 0xFFFFFFFF
    return x & 0xFFFFFFFF


def counter_garden(seed: int, actions: list[int]) -> dict[str, Any]:
    """Each accepted +/-1/5/10 changes the counter and plants one reproducible cell.

    Saturation is a no-op. Rewards depend on unique occupied cells (not counter
    farming); the resulting bit mask and specimens can be reused as test inputs.
    Undo is replay with the last action removed, reset is replay with no actions.
    """
    from pswlib.shared import _bounded_int
    _bounded_int(seed, "seed", 0, 0xFFFFFFFF)
    if not isinstance(actions, list) or len(actions) > 4096:
        raise ValueError("actions must be a list of at most 4096 steps")
    state, value, cells, history = seed, 0, {}, [0]
    for delta in actions:
        if type(delta) is not int or delta not in (-10, -5, -1, 1, 5, 10):
            raise ValueError("a step is +/-1, +/-5 or +/-10")
        next_value = max(-100, min(100, value + delta))
        if next_value == value:
            continue
        value = next_value
        history = ([value] + history)[:8]
        state = play_random(state)
        cell = state % 64
        state = play_random(state)
        cells[cell] = GARDEN_GLYPHS[state % len(GARDEN_GLYPHS)]
    mask = sum(1 << cell for cell in cells)
    return {"schema": PLAY_SCHEMA, "seed": seed, "value": value, "history": history,
            "cells": [[cell, cells[cell]] for cell in sorted(cells)], "mask": f"{mask:016x}",
            "rewards": list(GARDEN_REWARDS[:len(cells) // 8]), "actions": list(actions)}


def irony_round(seed: int, round_index: int) -> dict[str, Any]:
    """A shuffled six-card deck, three shuffled choices, no adjacent repeated cards across decks."""
    from pswlib.shared import _bounded_int
    _bounded_int(seed, "seed", 0, 0xFFFFFFFF)
    _bounded_int(round_index, "round", 0, 4095)
    state, previous, order = seed, None, []
    for _ in range(round_index // len(IRONY_CARDS) + 1):
        order = list(range(len(IRONY_CARDS)))
        for i in range(len(order) - 1, 0, -1):
            state = play_random(state)
            j = state % (i + 1)
            order[i], order[j] = order[j], order[i]
        if previous == order[0]:
            order[0], order[1] = order[1], order[0]
        previous = order[-1]
    index = order[round_index % len(order)]
    prompt, answer, wrong1, wrong2, explanation = IRONY_CARDS[index]
    state = play_random(state ^ round_index)
    correct = state % 3
    choices = [wrong1, wrong2]
    choices.insert(correct, answer)
    return {"card": index, "prompt": prompt, "choices": choices, "correct": correct, "explanation": explanation}


def timeline_events(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Explicit UTC instants, shown in each named IANA zone; stable UTC ordering.

    Does not implement booking, notifications, recurring schedules, or persistence.
    """
    from pswlib.shared import _bounded_int, _id_field, _text_field
    import datetime as dt
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    if not isinstance(entries, list) or len(entries) > 256:
        raise ValueError("provide at most 256 events")
    result, ids = [], set()
    for row in entries:
        if not isinstance(row, dict) or set(row) != {"id", "title", "zone", "utc_ms"}:
            raise ValueError("an event has id, title, zone and utc_ms")
        identifier = _id_field(row["id"], "event id", ids)
        title = _text_field(row["title"], "title", 120)
        zone = row["zone"]
        if not isinstance(zone, str) or not re.fullmatch(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*", zone):
            raise ValueError("zone must be an IANA name")
        millis = _bounded_int(row["utc_ms"], "utc_ms", 1577836800000, 2208988799999)
        try:
            local = dt.datetime.fromtimestamp(millis / 1000, dt.timezone.utc).astimezone(ZoneInfo(zone))
        except ZoneInfoNotFoundError as exc:
            raise ValueError("unknown zone or missing system tzdata") from exc
        result.append({**row, "id": identifier, "title": title, "local": local.isoformat(timespec="milliseconds")})
    return sorted(result, key=lambda row: row["utc_ms"])


def timeline_wall_to_utc(wall: str, zone: str, *, fold: int | None = None) -> int:
    """Convert a local appointment to UTC. Reject missing times; require fold for ambiguous times."""
    from pswlib.shared import _bounded_int
    import datetime as dt
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    if not isinstance(wall, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", wall):
        raise ValueError("local time must be YYYY-MM-DDTHH:MM")
    if fold is not None and (type(fold) is not int or fold not in (0, 1)):
        raise ValueError("fold must be 0 or 1")
    # Reuse the public event validator's zone policy and supported window.
    timeline_events([{"id": "check", "title": "check", "zone": zone, "utc_ms": 1577836800000}])
    local, tz = dt.datetime.fromisoformat(wall), ZoneInfo(zone)
    candidates = []
    for f in (0, 1):
        instant = local.replace(tzinfo=tz, fold=f).astimezone(dt.timezone.utc)
        if instant.astimezone(tz).replace(tzinfo=None) == local:
            candidates.append((instant - dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)) // dt.timedelta(milliseconds=1))
    candidates = sorted(set(candidates))
    if not candidates:
        raise ValueError("this local time does not exist in that zone")
    if len(candidates) == 2 and fold is None:
        raise ValueError("this local time occurs twice; choose fold=0 or fold=1")
    millis = candidates[fold or 0] if len(candidates) == 2 else candidates[0]
    _bounded_int(millis, "utc_ms", 1577836800000, 2208988799999)
    return millis


def play_document() -> str:
    from pswlib.sources import _JS, bundled_css
    from pswlib.shared import module_script
    from pswlib.page import render_document
    body = ('<main class="ui-page" data-play><h1>Play studio</h1>'
            '<p>押して庭を育て、スタンプを集める。結果はシードと操作から再現できます。保存・送信はしません。</p>'
            '<label>Seed <input class="ui-input" data-seed type="number" min="0" max="4294967295" value="42"></label>'
            '<section class="ui-panel"><h2>Counter garden</h2><p data-value role="status"></p>'
            '<div class="ui-studio-row"><label>Step <select data-step><option>1</option><option>5</option><option>10</option></select></label>'
            '<button class="ui-button" data-delta="1">+ step</button><button class="ui-button" data-delta="-1">− step</button>'
            '<button class="ui-button" data-undo>Undo</button><button class="ui-button" data-reset>Reset</button></div>'
            '<div data-garden style="display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:4px" aria-label="Generated garden"></div>'
            '<p data-rewards></p><details><summary>Replay and generated data</summary><button class="ui-button" data-generated-export>Export generated test input</button>'
            '<pre class="ui-output" data-generated style="white-space:pre-wrap;overflow-wrap:anywhere"></pre><label>Replay JSON<textarea class="ui-input" data-replay rows="4" style="width:100%;box-sizing:border-box"></textarea></label>'
            '<button class="ui-button" data-export>Export to text</button> <button class="ui-button" data-import>Replay from text</button>'
            '<p data-play-status role="status"></p></details></section>'
            '<section class="ui-panel"><h2>Irony quest</h2><p>矛盾している点を選ぶと1点。6問で一周します。</p><p data-irony></p>'
            '<div data-choices class="ui-studio-row"></div><p data-score></p><p data-explanation role="status"></p>'
            '<button class="ui-button" data-next>Next card</button></section></main>')
    return render_document(trusted_html=body + module_script(_JS["play.js"]), title="Play studio", css=bundled_css())


def timeline_document(entries: list[dict[str, Any]] | None = None) -> str:
    from pswlib.sources import _JS, bundled_css
    from pswlib.shared import module_script, script_json
    from pswlib.page import render_document
    rows = timeline_events([] if entries is None else entries)
    data = script_json([{k: row[k] for k in ("id", "title", "zone", "utc_ms")} for row in rows])
    body = ('<main class="ui-page" data-timeline><h1>Zoned timeline</h1><p>UTCの時点で並べ、各予定のタイムゾーンを明示します。予約送信・通知・保存は行いません。</p>'
            '<form data-add-event class="ui-panel" style="display:grid;gap:12px"><label style="display:grid;gap:4px">Title <input class="ui-input" name="title" required maxlength="120"></label> '
            '<label style="display:grid;gap:4px">Local date and time <input class="ui-input" name="wall" type="datetime-local" required min="2020-01-01T00:00" max="2039-12-31T23:59"></label> '
            '<label style="display:grid;gap:4px">IANA zone <input class="ui-input" name="zone" required value="Asia/Tokyo"></label> '
            '<label style="display:grid;gap:4px">Repeated local time <select name="fold"><option value="">Ask if ambiguous</option><option value="0">Earlier</option><option value="1">Later</option></select></label> '
            '<button class="ui-button" type="submit">Add event</button></form><details><summary>Import / export events</summary>'
            '<label style="display:grid;gap:4px">Events JSON<textarea class="ui-input" data-events rows="8" style="width:100%;box-sizing:border-box">' + escape(data) + '</textarea></label>'
            '<button class="ui-button" data-render-events>Show timeline</button></details><p role="status" data-events-status></p><ol data-event-list></ol></main>')
    return render_document(trusted_html=body + module_script(_JS["timeline.js"]), title="Zoned timeline", css=bundled_css())
