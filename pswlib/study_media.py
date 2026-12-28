"""Study cards, mode panels and the media timeline, split out of pysaiyanweboo.py (#710).

``study_html`` draws study cards, ``mode_panels_html`` mounts simulation, explanation and quiz as tabs, and
``media_timeline_html`` draws a media timeline from ``media_timeline_spec``.
``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.study_media``.
Helpers that still live in ``pysaiyanweboo`` are bound into this module's globals on the first call, so this module
can be imported while ``pysaiyanweboo`` is still loading.
"""
from __future__ import annotations

import functools
import sys
from collections.abc import Mapping
from html import escape
from typing import Any

from pswlib import controls as controlslib  # 🎛️ #710: page controls live in pswlib/controls.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib.assets import asset_text

_ENTRY_NAMES = (
    "_SLUG40", "_bounded_int", "_element_id", "_spec_text", "gif_frame_order",
)
_bound = False


def _bind_entry() -> None:
    """Copy the helpers that still live in ``pysaiyanweboo`` into this module's globals, once it has finished loading."""
    global _bound
    if _bound:
        return
    entry = sys.modules.get("pysaiyanweboo")
    if entry is None or not hasattr(entry, "main"):
        import pysaiyanweboo as entry  # noqa: F811
    from pswlib import shared as sharedlib  # #710: shared helpers live in pswlib/shared.py
    from pswlib import sources as sourceslib  # #710: browser modules and stylesheets live in pswlib/sources.py
    from pswlib import parts as partslib  # #710: page parts live in pswlib/parts.py
    from pswlib import gif as giflib  # #710: GIF documents live in pswlib/gif.py
    from pswlib import components as componentslib  # 🧩 #710: components live in pswlib/components.py
    from pswlib import object_part_colors as objectpartslib  # 🎨 #710: object part colors live in pswlib/object_part_colors.py
    from pswlib import site as sitelib  # 🏠 #710: examples and the front page live in pswlib/site.py
    sources = {name: (sharedlib if hasattr(sharedlib, name) else sourceslib if hasattr(sourceslib, name) else partslib if hasattr(partslib, name) else giflib if hasattr(giflib, name) else componentslib if hasattr(componentslib, name) else objectpartslib if hasattr(objectpartslib, name) else sitelib if hasattr(sitelib, name) else entry) for name in _ENTRY_NAMES}
    missing = [name for name, src in sources.items() if not hasattr(src, name)]
    if missing:
        raise ImportError(f"pysaiyanweboo is missing {missing}")
    globals().update({name: getattr(src, name) for name, src in sources.items()})
    _bound = True


def _from_entry(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        _bind_entry()
        return fn(*args, **kwargs)
    return wrapper


@_from_entry
def study_validate(spec: Any) -> dict:
    """Generic study set: one stable id, ordered questions, plain text (not HTML).

    Optional example/formula/hint/bound are separate paragraphs. Answer indexes
    are zero-based. A result is a session result, not proof of mastery.
    """
    if not isinstance(spec, dict) or set(spec) - {"id", "questions", "title", "page_size"}:
        raise ValueError("study has id, questions and optional title and page_size")
    key = spec.get("id")
    if not isinstance(key, str) or not _SLUG40.fullmatch(key):
        raise ValueError("study id is 1..40 of a-z, 0-9 and -")
    questions = spec.get("questions")
    if not isinstance(questions, list) or not 1 <= len(questions) <= 200:
        raise ValueError("study has 1..200 questions")
    page_size = spec.get("page_size", 10)
    if type(page_size) is not int or not 1 <= page_size <= 200:
        raise ValueError("study page_size is 1..200")
    result = []
    for q in questions:
        if not isinstance(q, dict) or set(q) - {"question", "choices", "answer", "explain", "example", "formula", "hint", "bound"}:
            raise ValueError("unknown study question field")
        choices = q.get("choices")
        if not isinstance(choices, list) or not 2 <= len(choices) <= 8:
            raise ValueError("study question has 2..8 choices")
        choices = [_spec_text(c, "choice", limit=1000, required=True) for c in choices]
        if len({c.strip() for c in choices}) != len(choices):
            raise ValueError("study choices must be distinct")
        answer = q.get("answer")
        if type(answer) is not int or not 0 <= answer < len(choices):
            raise ValueError("study answer is a zero-based choice index")
        item = {"question": _spec_text(q.get("question"), "question", required=True),
                "choices": choices, "answer": answer,
                "explain": _spec_text(q.get("explain"), "explanation", required=True)}
        for field in ("example", "formula", "hint", "bound"):
            if field in q:
                item[field] = _spec_text(q[field], field, required=True)
        result.append(item)
    return {"id": key, "title": _spec_text(spec.get("title", "演習"), "study title", limit=200, required=True),
            "questions": result, "page_size": page_size}


@_from_entry
def _study_paragraphs(value: str) -> str:
    return "".join(f"<p>{escape(p)}</p>" for p in value.split("\n\n") if p.strip())


@_from_entry
def study_html(spec: Any) -> str:
    """Static-first question cards, native radio choices and collapsible solutions.

    No network or storage; a host supplies content. Formula text is Unicode
    (not executable TeX/HTML). Use component_parts("study", spec) for the script
    and styling, or a study block in page_document().
    """
    data = study_validate(spec)
    key = "ui-study-" + data["id"]
    questions = data["questions"]
    cards = []
    for i, q in enumerate(questions, 1):
        ident = f"{key}-{i}"
        example = ('<div class="ui-study-example"><strong>具体例</strong>'
                   + _study_paragraphs(q["example"]) + '</div>') if "example" in q else ""
        formula = f'<p class="ui-study-formula">{escape(q["formula"])}</p>' if "formula" in q else ""
        hint = ('<details><summary>ヒント</summary>' + _study_paragraphs(q["hint"]) + '</details>') if "hint" in q else ""
        choices = "".join(f'<label class="ui-study-choice"><input type="radio" name="{ident}" value="{j}">'
                          f'<span>{chr(65+j)}. {escape(c)}</span></label>' for j, c in enumerate(q["choices"]))
        bound = ('<div class="ui-study-bound"><strong>大小・上下限</strong>'
                 + _study_paragraphs(q["bound"]) + '</div>') if "bound" in q else ""
        cards.append(f'<article class="ui-card ui-study-card" data-study-answer="{q["answer"]}">'
                     f'{example}{formula}<fieldset><legend>{i}. {escape(q["question"])}</legend>'
                     f'{hint}{choices}</fieldset><p data-study-result role="status" hidden></p>'
                     f'<details data-study-solution><summary>正解・解説</summary>'
                     f'<p><strong>正解: {chr(65+q["answer"])}. {escape(q["choices"][q["answer"]])}</strong></p>'
                     f'{_study_paragraphs(q["explain"])}{bound}</details></article>')
    gauge = controlslib.progress_html("回答済み", id=key + "-progress", value=0, maximum=len(cards))
    pages = -(-len(cards) // data["page_size"])
    navigation = ""
    if pages > 1:
        pager = controlslib.pager_html(pages, variant="slider", label="問題の移動",
                           words={"page": "表示範囲"}, id=key + "-pager")
        navigation = '<div data-study-nav hidden>' + pager + '</div>'
    return (f'<section class="ui-study ui-panel" id="{key}" data-ui-study data-study-page-size="{data["page_size"]}" aria-labelledby="{key}-title">'
            f'<h2 id="{key}-title">{escape(data["title"])}</h2>'
            f'<div data-study-controls hidden>{gauge}<button type="button" data-study-grade>採点</button>'
            '<label><input type="checkbox" data-study-wrong disabled> 誤答のみ</label>'
            '<p data-study-score role="status"></p></div>' + "".join(cards)
            + '<p data-study-empty hidden role="status">表示する問題はありません。</p>'
            + navigation + '<p class="ui-muted">この演習での正解は習得確定を意味しません。</p></section>')


@_from_entry
def study_css() -> str:
    """Only pages using a study set need these layout rules."""
    return ("@layer components{.ui-study,.ui-study-card,.ui-study fieldset{min-width:0}"
            ".ui-study fieldset{border:0;padding:0;margin:.5rem 0}"
            ".ui-study legend{font-weight:600;max-width:100%;overflow-wrap:anywhere}"
            ".ui-study p,.ui-study summary,.ui-study-choice span{overflow-wrap:anywhere}"
            ".ui-study-formula{white-space:pre-wrap;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}"
            ".ui-study-choice{display:flex;align-items:center;gap:.6rem;min-height:44px;padding:.25rem .4rem;"
            "border-bottom:1px solid var(--ui-border);cursor:pointer}"
            ".ui-study-choice input{flex:none}.ui-study-choice span{min-width:0}"
            ".ui-study [data-study-controls]{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap}"
            ".ui-study [data-study-nav][hidden],.ui-study [data-study-empty][hidden]{display:none}"
            ".ui-study [data-study-controls][hidden],.ui-study-card[hidden],.ui-study [data-study-result][hidden]{display:none}"
            ".ui-study [data-study-controls] [data-ui-progress],.ui-study [data-study-score]{flex-basis:100%}"
            ".ui-study [data-study-grade]{min-height:44px}.ui-study summary{cursor:pointer;min-height:32px}"
            ".ui-study-card[data-study-state=wrong] [data-study-result]{color:var(--ui-danger)}"
            ".ui-study-card[data-study-state=correct] [data-study-result]{color:var(--ui-accent)}}")


MODE_PANELS = ("simulation", "explanation", "quiz")


_MODE_PANEL_LABELS = {"simulation": "シミュレーション", "explanation": "解説", "quiz": "クイズ"}


@_from_entry
def mode_panels_html(panels: Any, *, id: str, labels: Mapping[str, str] | None = None) -> str:
    """🗂️ One region that mounts simulation, explanation and quiz as radio tabs (no script).

    ``panels`` maps each of ``simulation``, ``explanation`` and ``quiz`` to trusted HTML.
    Hosts keep live canvases in the simulation panel and fill the quiz panel with ``quiz_html``.
    """
    if not isinstance(panels, Mapping) or set(panels) != set(MODE_PANELS):
        raise ValueError("mode panels need simulation, explanation and quiz")
    names = dict(_MODE_PANEL_LABELS)
    if labels is not None:
        if not isinstance(labels, Mapping) or set(labels) - set(MODE_PANELS):
            raise ValueError("mode panel labels name simulation, explanation or quiz")
        for key, value in labels.items():
            names[key] = _spec_text(value, "mode panel label", limit=100, required=True)
    if not isinstance(id, str) or not _SLUG40.fullmatch(id):
        raise ValueError("tabs id is 1..40 of a-z, 0-9 and -")
    return pagelib._tabs_markup([(names[mode], panels[mode]) for mode in MODE_PANELS], id=id,
                        container_class="ui-tabs ui-mode-panels", container_attrs=" data-ui-mode-panels",
                        panel_attrs=tuple(f' data-ui-mode="{mode}"' for mode in MODE_PANELS))


@_from_entry
def mode_panels_css() -> str:
    """The tab rules, which the mode strip shares; not part of bundled_css()."""
    return pagelib.tabs_css()


MEDIA_MAX_US = 86_400_000_000


MEDIA_MAX_CLIPS = 512


@_from_entry
def media_timeline_spec(tracks: Any, *, duration_us: int) -> dict:
    """Validate a detached, display-only relative timeline (integer microseconds).

    Each track has id, label, clips. Each clip has id, label, start_us, duration_us.
    Tracks preserve their order, clips sort by time, gaps remain gaps. Use separate
    tracks for simultaneous clips; overlapping clips in one track are rejected.
    No audio/video files, playback, conversion or persistence are performed.
    """
    total = _bounded_int(duration_us, "timeline duration_us", 1, MEDIA_MAX_US)
    if not isinstance(tracks, list) or not 1 <= len(tracks) <= 16:
        raise ValueError("timeline needs 1..16 tracks")
    rows, track_ids, count = [], set(), 0
    for track in tracks:
        if not isinstance(track, dict) or set(track) != {"id", "label", "clips"}:
            raise ValueError("track needs id, label, clips")
        key = _element_id(track["id"])
        if len(key) > 80 or key in track_ids:
            raise ValueError("unique bounded track ids required")
        track_ids.add(key)
        label = _spec_text(track["label"], "track label", limit=120, required=True)
        clips = track["clips"]
        if not isinstance(clips, list) or count + len(clips) > MEDIA_MAX_CLIPS:
            raise ValueError("timeline clip limit")
        count += len(clips)
        items, clip_ids = [], set()
        for clip in clips:
            if not isinstance(clip, dict) or set(clip) != {"id", "label", "start_us", "duration_us"}:
                raise ValueError("clip needs id, label, start_us, duration_us")
            clip_id = _element_id(clip["id"])
            if len(clip_id) > 80 or clip_id in clip_ids:
                raise ValueError("unique bounded clip ids within a track required")
            clip_ids.add(clip_id)
            start = _bounded_int(clip["start_us"], "clip start_us", 0, total - 1)
            length = _bounded_int(clip["duration_us"], "clip duration_us", 1, total - start)
            items.append({"id": clip_id, "label": _spec_text(clip["label"], "clip label",
                          limit=120, required=True), "start_us": start, "duration_us": length})
        items.sort(key=lambda clip: clip["start_us"])
        end = 0
        for item in items:
            if item["start_us"] < end:
                raise ValueError("overlapping clips need separate tracks")
            end = item["start_us"] + item["duration_us"]
        rows.append({"id": key, "label": label, "clips": items})
    return {"duration_us": total, "tracks": rows}


@_from_entry
def _media_active(spec, position_us):
    at = _bounded_int(position_us, "position_us", 0, spec["duration_us"])
    return {row["id"]: clip["id"] for row in spec["tracks"] for clip in row["clips"]
            if clip["start_us"] <= at < clip["start_us"] + clip["duration_us"]}


@_from_entry
def media_timeline_at(tracks: Any, *, duration_us: int, position_us: int) -> dict[str, str]:
    """Active track ID → clip ID at one supplied time. Gaps and the exclusive end are empty."""
    return _media_active(media_timeline_spec(tracks, duration_us=duration_us), position_us)


@_from_entry
def media_audio_track(notes: Any, *, id: str = "audio", label: str = "音符") -> dict:
    """Project a caller-supplied integer-microsecond score; retain exact note timing."""
    if not isinstance(notes, list) or len(notes) > MEDIA_MAX_CLIPS:
        raise ValueError("invalid note plan")
    clips = []
    for i, note in enumerate(notes):
        if not isinstance(note, dict) or not {"note", "start_us", "duration_us"} <= note.keys():
            raise ValueError("expected planned note")
        clips.append({"id": f"note-{i}", "label": note["note"],
                      "start_us": note["start_us"], "duration_us": note["duration_us"]})
    return media_timeline_spec([{"id": id, "label": label, "clips": clips}],
                               duration_us=MEDIA_MAX_US)["tracks"][0]


@_from_entry
def media_frame_track(delays_ms: Any, *, order: str = "forward",
                      id: str = "video", label: str = "映像") -> dict:
    """Project requested frame holds using the existing gif_frame_order.

    These are scheduled source holds, not post-quantization/encoded GIF timing.
    """
    if not isinstance(delays_ms, list) or len(delays_ms) > MEDIA_MAX_CLIPS:
        raise ValueError("invalid frame holds")
    delays = [_bounded_int(d, "frame delay ms", 1, 60_000) for d in delays_ms]
    indices = gif_frame_order(len(delays), order)
    clips, start = [], 0
    for i, frame in enumerate(indices):
        duration = delays[frame] * 1000
        clips.append({"id": f"frame-{i}", "label": f"Frame {frame + 1}",
                      "start_us": start, "duration_us": duration})
        start += duration
    return media_timeline_spec([{"id": id, "label": label, "clips": clips}],
                               duration_us=MEDIA_MAX_US)["tracks"][0]


_MEDIA_TIMELINE_CSS = asset_text("media-timeline-css.css")


@_from_entry
def media_timeline_css() -> str:
    return _MEDIA_TIMELINE_CSS


@_from_entry
def media_timeline_html(tracks: Any, *, duration_us: int, position_us: int = 0,
                        label: str = "タイムライン") -> str:
    """Static track/clip view; the caller owns the observed playback position."""
    spec = media_timeline_spec(tracks, duration_us=duration_us)
    total = spec["duration_us"]
    active = _media_active(spec, position_us)
    title = escape(_spec_text(label, "timeline label", limit=120, required=True), quote=True)
    def pct(value):
        return f"{value * 100 / total:.12f}%"
    def sec(value):
        return f"{value // 1_000_000}.{value % 1_000_000:06d}".rstrip("0").rstrip(".")
    parts = [f'<figure class="ui-media-timeline" data-ui-media-timeline data-duration-us="{total}" data-position-us="{position_us}"'
             f' style="--ui-media-position:{pct(position_us)}"><figcaption>{title}</figcaption>',
             f'<div class="ui-media-axis"><span>0 s</span><span>{sec(total)} s</span></div>']
    for track in spec["tracks"]:
        name = escape(track["label"], quote=True)
        parts.append(f'<div class="ui-media-track" data-track="{track["id"]}"><span class="ui-media-label">{name}</span>'
                     f'<ol class="ui-media-lane" aria-label="{name}">')
        for clip in track["clips"]:
            start, length = clip["start_us"], clip["duration_us"]
            text = escape(clip["label"], quote=True)
            description = f"{text}: {sec(start)}–{sec(start + length)} s"
            current = ' aria-current="time"' if active.get(track["id"]) == clip["id"] else ""
            parts.append(f'<li class="ui-media-clip" data-clip="{clip["id"]}" data-start-us="{start}" data-duration-us="{length}"{current}'
                         f' style="left:{pct(start)};width:{pct(length)}" title="{description}" aria-label="{description}">{text}</li>')
        parts.append("</ol></div>")
    parts.append("</figure>")
    return "".join(parts)
