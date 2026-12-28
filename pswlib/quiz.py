"""Quiz: choice, multi, number and text questions, split out of pysaiyanweboo.py (Phase 4 of #711).

``quiz_validate`` checks a quiz spec, ``quiz_load`` reads one from a mapping, JSON or TOON text, ``quiz_html`` draws the static-first
cards and ``quiz_css`` their layout rules. ``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.quiz``.
The shared helpers stay in pysaiyanweboo; ``quiz.js`` stays in pysaiyanweboo's browser modules, so a page with a quiz block still
gets it from ``page_document`` and ``component_parts("quiz")``.
"""
from __future__ import annotations

import json
import math
from html import escape
from typing import Any

from pysaiyanweboo import _SLUG40, _spec_text
from pswlib.study_media import _study_paragraphs  # 📖 #710: study cards live in pswlib/study_media.py
from pswlib.controls import progress_html  # 🎛️ #710: page controls live in pswlib/controls.py

def _quiz_number(value: Any, label: str) -> float:
    if type(value) is bool or type(value) not in (int, float):
        raise ValueError(f"quiz {label} is a finite number")
    try:
        number = float(value)
    except OverflowError:
        raise ValueError(f"quiz {label} is a finite number") from None
    if not math.isfinite(number):
        raise ValueError(f"quiz {label} is a finite number")
    return number


def _quiz_validate_question(q: Any) -> dict[str, Any]:
    allowed = {"question", "kind", "choices", "answer", "tolerance", "unit", "hints", "hint", "explain", "model"}
    if not isinstance(q, dict) or set(q) - allowed:
        raise ValueError("unknown quiz question field")
    kind = q.get("kind")
    if kind is None:
        kind = "choice" if "choices" in q else "number" if type(q.get("answer")) in (int, float) and type(q.get("answer")) is not bool else None
    if kind not in ("choice", "multi", "number", "text"):
        raise ValueError("quiz question kind is choice, multi, number or text")
    item: dict[str, Any] = {"kind": kind, "question": _spec_text(q.get("question"), "question", required=True),
                            "explain": _spec_text(q.get("explain"), "explanation", required=True)}
    if kind in ("choice", "multi"):
        if "tolerance" in q or "unit" in q:
            raise ValueError("a choice question has no tolerance or unit")
        choices = q.get("choices")
        if not isinstance(choices, list) or not 2 <= len(choices) <= 8:
            raise ValueError("quiz question has 2..8 choices")
        choices = [_spec_text(c, "choice", limit=1000, required=True) for c in choices]
        if len({c.strip() for c in choices}) != len(choices):
            raise ValueError("quiz choices must be distinct")
        answer = q.get("answer")
        if kind == "choice":
            if type(answer) is not int or not 0 <= answer < len(choices):
                raise ValueError("quiz answer is a zero-based choice index")
        else:
            if (not isinstance(answer, list) or not 1 <= len(answer) <= len(choices)
                    or any(type(a) is not int or not 0 <= a < len(choices) for a in answer)
                    or len(set(answer)) != len(answer)):
                raise ValueError("quiz multi answer is a nonempty set of distinct choice indices")
            answer = sorted(answer)
        item.update(choices=choices, answer=answer)
    elif kind == "text":
        if any(field in q for field in ("choices", "tolerance", "unit")):
            raise ValueError("a text question has no choices, tolerance or unit")
        answer = q.get("answer")
        answers = [answer] if isinstance(answer, str) else answer
        if not isinstance(answers, list) or not 1 <= len(answers) <= 20:
            raise ValueError("quiz text answer is a string or 1..20 alternatives")
        answers = [_spec_text(a, "text answer", limit=1000, required=True) for a in answers]
        if any("\n" in a for a in answers) or len(set(answers)) != len(answers):
            raise ValueError("quiz text answers must be distinct single lines")
        item["answer"] = answers
    else:
        if "choices" in q:
            raise ValueError("a number question has no choices")
        item["answer"] = _quiz_number(q.get("answer"), "answer")
        item["tolerance"] = _quiz_number(q.get("tolerance", 0), "tolerance")
        if item["tolerance"] < 0:
            raise ValueError("quiz tolerance is a finite number")
        if "unit" in q:
            item["unit"] = _spec_text(q["unit"], "unit", limit=40, required=True)
    hints = q.get("hints", [q["hint"]] if "hint" in q else [])
    if "hints" in q and "hint" in q:
        raise ValueError("quiz hints is a list; hint is the one-step form")
    if not isinstance(hints, list) or len(hints) > 5:
        raise ValueError("quiz hints is a list of at most 5 texts")
    item["hints"] = [_spec_text(h, "hint", required=True) for h in hints]
    if "model" in q:
        item["model"] = _spec_text(q["model"], "model", limit=80, required=True)
    return item


def quiz_validate(spec: Any) -> dict:
    """Generic quiz set from JSON or a mapping: choice, multi, number or text, staged hints.

    Domain generation, model lookup and mastery stay with the caller. ``model`` is an optional
    host reference (for example an ffss model id) and is not rendered as HTML.
    """
    if not isinstance(spec, dict) or set(spec) - {"id", "questions", "title"}:
        raise ValueError("quiz has id, questions and optional title")
    key = spec.get("id")
    if not isinstance(key, str) or not _SLUG40.fullmatch(key):
        raise ValueError("quiz id is 1..40 of a-z, 0-9 and -")
    questions = spec.get("questions")
    if not isinstance(questions, list) or not 1 <= len(questions) <= 200:
        raise ValueError("quiz has 1..200 questions")
    result = [_quiz_validate_question(q) for q in questions]
    return {"id": key, "title": _spec_text(spec.get("title", "クイズ"), "quiz title", limit=200, required=True),
            "questions": result}


def quiz_load(source: Any) -> dict:
    """A quiz spec from a mapping, JSON text, or TOON text (Ironmate's reader)."""
    if isinstance(source, dict):
        return quiz_validate(source)
    if not isinstance(source, str):
        raise ValueError("quiz source is a mapping, JSON or TOON text")
    text = source.strip()
    if not text:
        raise ValueError("quiz source is a mapping, JSON or TOON text")
    if text[0] in "{[":
        return quiz_validate(json.loads(text))
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib.json_structure import parse_toon
    return quiz_validate(parse_toon(text))


def quiz_html(spec: Any) -> str:
    """Static-first quiz cards: choices, multiple choices, number or text, hints, explanation, progress, retry.

    Without JavaScript every question, hint and answer stays readable. ``component_parts("quiz", spec)``
    or a ``quiz`` page block adds immediate grading. Existing renderers fill ``[data-quiz-explain-slot]``.
    """
    data = quiz_validate(spec if isinstance(spec, dict) else quiz_load(spec))
    key = "ui-quiz-" + data["id"]
    cards = []
    for i, q in enumerate(data["questions"], 1):
        ident = f"{key}-{i}"
        hints = "".join(
            f'<details data-quiz-hint-static="{n}"><summary>ヒント {n}</summary>{_study_paragraphs(h)}</details>'
            f'<p data-quiz-hint-text="{n}" hidden>{escape(h)}</p>'
            for n, h in enumerate(q["hints"], 1))
        hint_btn = ('<button type="button" class="ui-button" data-quiz-hint hidden>ヒント</button>' if q["hints"] else "")
        if q["kind"] == "choice":
            answer_attr = str(q["answer"])
            body = "".join(f'<label class="ui-quiz-choice"><input type="radio" name="{ident}" value="{j}">'
                           f'<span>{chr(65+j)}. {escape(c)}</span></label>' for j, c in enumerate(q["choices"]))
            shown = f'{chr(65+q["answer"])}. {escape(q["choices"][q["answer"]])}'
        elif q["kind"] == "multi":
            answer_attr = json.dumps(q["answer"], separators=(",", ":"))
            body = "".join(f'<label class="ui-quiz-choice"><input type="checkbox" name="{ident}" value="{j}">'
                           f'<span>{chr(65+j)}. {escape(c)}</span></label>' for j, c in enumerate(q["choices"]))
            shown = " / ".join(f'{chr(65+j)}. {escape(q["choices"][j])}' for j in q["answer"])
        elif q["kind"] == "text":
            answer_attr = json.dumps(q["answer"], ensure_ascii=False, separators=(",", ":"))
            body = ('<label class="ui-quiz-number">文字回答 '
                    '<input class="ui-input" type="text" maxlength="2000" data-quiz-text></label>')
            shown = " / ".join(escape(a) for a in q["answer"])
        else:
            answer_attr = str(int(q["answer"])) if float(q["answer"]).is_integer() else str(q["answer"])
            unit = f' {escape(q["unit"])}' if "unit" in q else ""
            body = (f'<label class="ui-quiz-number">数値{unit} '
                    f'<input class="ui-input" type="number" step="any" inputmode="decimal" data-quiz-number></label>')
            shown = escape(answer_attr) + unit
        model = f' data-quiz-model="{escape(q["model"], quote=True)}"' if "model" in q else ""
        tol = f' data-quiz-tolerance="{q["tolerance"]}"' if q["kind"] == "number" else ""
        cards.append(
            f'<article class="ui-card ui-quiz-card" data-quiz-kind="{q["kind"]}" data-quiz-answer="{escape(answer_attr, quote=True)}"{tol}{model}>'
            f'<fieldset><legend>{i}. {escape(q["question"])}</legend>{hint_btn}{hints}{body}'
            f'<button type="button" class="ui-button" data-quiz-submit hidden>回答</button></fieldset>'
            f'<p data-quiz-feedback role="status" hidden></p>'
            f'<div data-quiz-explain hidden><div data-quiz-explain-slot>{_study_paragraphs(q["explain"])}</div></div>'
            f'<details data-quiz-static><summary>正解・解説</summary><p><strong>正解: {shown}</strong></p>'
            f'{_study_paragraphs(q["explain"])}</details></article>')
    gauge = progress_html("回答済み", id=key + "-progress", value=0, maximum=len(cards))
    return (f'<section class="ui-quiz ui-panel" id="{key}" data-ui-quiz aria-labelledby="{key}-title">'
            f'<h2 id="{key}-title">{escape(data["title"])}</h2>'
            f'<div data-quiz-controls hidden>{gauge}<p data-quiz-place></p></div>'
            + "".join(cards)
            + '<div data-quiz-summary hidden><p data-quiz-score role="status"></p>'
            '<button type="button" class="ui-button" data-quiz-retry>もう一度</button>'
            '<button type="button" class="ui-button" data-quiz-retry-wrong>間違い直し</button></div>'
            '<p class="ui-muted">このクイズでの正解は習得確定を意味しません。</p></section>')


def quiz_css() -> str:
    """Only pages using a quiz need these layout rules; they stay out of bundled_css()."""
    return ("@layer components{.ui-quiz,.ui-quiz-card,.ui-quiz fieldset{min-width:0}"
            ".ui-quiz fieldset{border:0;padding:0;margin:.5rem 0}"
            ".ui-quiz legend{font-weight:600;max-width:100%;overflow-wrap:anywhere}"
            ".ui-quiz p,.ui-quiz summary,.ui-quiz-choice span{overflow-wrap:anywhere}"
            ".ui-quiz-choice{display:flex;align-items:center;gap:.6rem;min-height:44px;padding:.25rem .4rem;"
            "border-bottom:1px solid var(--ui-border);cursor:pointer}"
            ".ui-quiz-choice input{flex:none}.ui-quiz-choice span{min-width:0}"
            ".ui-quiz-number{display:inline-flex;align-items:center;gap:8px;min-height:44px}"
            ".ui-quiz [data-quiz-controls],.ui-quiz [data-quiz-summary]{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap}"
            ".ui-quiz [data-quiz-controls][hidden],.ui-quiz [data-quiz-summary][hidden],.ui-quiz-card[hidden],"
            ".ui-quiz [data-quiz-feedback][hidden],.ui-quiz [data-quiz-explain][hidden],"
            ".ui-quiz [data-quiz-hint][hidden],.ui-quiz [data-quiz-hint-text][hidden],"
            ".ui-quiz [data-quiz-submit][hidden],.ui-quiz [data-quiz-static][hidden]{display:none}"
            ".ui-quiz [data-quiz-controls] [data-ui-progress],.ui-quiz [data-quiz-score],.ui-quiz [data-quiz-place]{flex-basis:100%}"
            ".ui-quiz .ui-button{min-height:44px}.ui-quiz summary{cursor:pointer;min-height:32px}"
            ".ui-quiz-card[data-quiz-state=wrong] [data-quiz-feedback]{color:var(--ui-danger)}"
            ".ui-quiz-card[data-quiz-state=correct] [data-quiz-feedback]{color:var(--ui-accent)}}")
