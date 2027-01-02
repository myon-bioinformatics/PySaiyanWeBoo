"""Regression tests for the generic quiz and simulation/explanation/quiz mode panels."""
import copy
import json
from pathlib import Path

import pytest

import pysaiyanweboo as ui
from pswlib import components as componentslib  # #710: split out of pysaiyanweboo.py
from pswlib import theme as themelib  # #710: split out of pysaiyanweboo.py
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import study_media as studylib  # 📖 #710: study cards, mode panels and the media timeline live in pswlib/study_media.py
from pswlib import quiz   # ❓ #711 Phase 4: the quiz lives in pswlib/quiz.py
from support import blueprobe

ROOT = Path(__file__).resolve().parents[1]
SPEC = {"id": "affine", "title": "計算クイズ", "questions": [
    {"question": "Var(Y) は？", "choices": ["5", "20", "107"],
     "answer": 1, "hints": ["定数の加算に注目", "分散は a² 倍"],
     "explain": "2² × 5 = 20"},
    {"kind": "number", "question": "<script>alert(1)</script>", "answer": 9.8,
     "tolerance": 0.05, "unit": "m/s²", "hint": "地球表面",
     "explain": "およそ 9.8 m/s²", "model": "free-fall"},
]}


def test_quiz_page_and_component_share_question_markup():
    original = copy.deepcopy(SPEC)
    html = quiz.quiz_html(SPEC)
    assert SPEC == original
    assert html.count('data-quiz-kind=') == 2
    assert html.count('type="radio"') == 3
    assert 'data-quiz-number' in html and 'data-quiz-tolerance="0.05"' in html
    assert 'data-quiz-model="free-fall"' in html
    assert 'data-quiz-explain-slot' in html
    assert '<script>alert(1)</script>' not in html and '&lt;script&gt;' in html
    assert 'data-quiz-controls hidden' in html
    parts = componentslib.component_parts("quiz", SPEC)
    assert parts["html"] == html and "function bindQuiz" in parts["js"]
    assert "function setProgress(" in parts["js"]
    assert quiz.quiz_css() in parts["css"] and quiz.quiz_css() not in sourceslib.bundled_css()
    page = pagelib.page_document({"schema": pagelib.PAGE_SCHEMA, "title": "Example", "blocks": [
        {"type": "quiz", **SPEC}]})
    assert html in page and page.count("function bindQuiz(") == 1
    tree = blueprobe.HtmlTree(html)
    assert tree.css("[data-quiz-explain-slot]")
    assert tree.css("[data-quiz-hint-text]")


def test_quiz_load_reads_json_and_toon():
    loaded = quiz.quiz_load((ROOT / "tests/fixtures/quiz_affine.toon").read_text(encoding="utf-8"))
    assert loaded["id"] == "affine" and loaded["questions"][1]["kind"] == "number"
    assert quiz.quiz_html(loaded) == quiz.quiz_html({
        "id": "affine", "title": "計算クイズ", "questions": [
            {"question": "Var(Y) は？", "choices": ["5", "20", "107"], "answer": 1,
             "hints": ["定数の加算に注目", "分散は a² 倍"], "explain": "2² × 5 = 20"},
            {"kind": "number", "question": "g は？", "answer": 9.8, "tolerance": 0.05,
             "unit": "m/s²", "hint": "地球表面", "explain": "およそ 9.8 m/s²", "model": "free-fall"},
        ]})
    assert quiz.quiz_load('{"id":"n","questions":[{"question":"1+1?","choices":["1","2"],"answer":1,"explain":"2"}]}')["id"] == "n"


@pytest.mark.parametrize("change", [
    lambda s: s.update(id="x\"><script>"),
    lambda s: s.update(questions=[]),
    lambda s: s["questions"][0].update(answer=True),
    lambda s: s["questions"][0].update(answer=3),
    lambda s: s["questions"][0].update(choices=["same", " same "]),
    lambda s: s["questions"][0].update(extra="unknown"),
    lambda s: s["questions"][1].update(answer=True),
    lambda s: s["questions"][1].update(tolerance=-1),
    lambda s: s["questions"][1].update(choices=["1", "2"]),
    lambda s: s["questions"][0].update(hints=["a"] * 6),
])
def test_quiz_rejects_invalid_spec(change):
    spec = copy.deepcopy(SPEC)
    change(spec)
    with pytest.raises(ValueError):
        quiz.quiz_html(spec)


def test_mode_panels_mount_the_three_regions_without_a_script():
    html = studylib.mode_panels_html({
        "simulation": "<p>run</p>", "explanation": "<p>note</p>", "quiz": quiz.quiz_html(SPEC),
    }, id="lab")
    assert 'data-ui-mode-panels' in html
    assert html.count('data-ui-mode="simulation"') == 1
    assert 'data-ui-mode="explanation"' in html and 'data-ui-mode="quiz"' in html
    assert "シミュレーション" in html and "解説" in html and "クイズ" in html
    parts = componentslib.component_parts("mode-panels", {
        "simulation": "<p>run</p>", "explanation": "<p>note</p>", "quiz": "<p>ask</p>"}, id="lab")
    assert parts["js"] == "" and studylib.mode_panels_css() in parts["css"]
    assert quiz.quiz_css() not in sourceslib.bundled_css() and ".ui-mode-panels{" not in sourceslib.bundled_css()
    page = pagelib.page_document({"schema": pagelib.PAGE_SCHEMA, "title": "Lab", "blocks": [{
        "type": "mode-panels", "id": "lab", "panels": [
            {"mode": "simulation", "blocks": [{"type": "text", "text": "run"}]},
            {"mode": "explanation", "blocks": [{"type": "text", "text": "note"}]},
            {"mode": "quiz", "blocks": [{"type": "quiz", **SPEC}]},
        ]}]})
    assert 'data-ui-mode="quiz"' in page and "function bindQuiz(" in page
    assert page.count(pagelib.tabs_css()) == 1
    with pytest.raises(ValueError):
        studylib.mode_panels_html({"simulation": "", "quiz": ""}, id="lab")
    with pytest.raises(ValueError):
        pagelib.page_document({"schema": pagelib.PAGE_SCHEMA, "title": "Lab", "blocks": [{
            "type": "mode-panels", "id": "lab", "panels": [
                {"mode": "simulation", "blocks": []}, {"mode": "quiz", "blocks": []}]}]})


@pytest.mark.parametrize("host", ["simulation", "explanation", "quiz"])
def test_mode_panels_keep_direct_modes_when_tabs_are_nested(host):
    nested = pagelib.tabs_html([("A", "<p>A</p>"), ("B", "<p>B</p>")], id="nested")
    panels = {"simulation": "<p>S</p>", "explanation": "<p>E</p>", "quiz": "<p>Q</p>"}
    panels[host] = nested
    html = studylib.mode_panels_html(panels, id="lab")
    tree = blueprobe.HtmlTree(html)
    outer = tree.css("[data-ui-mode-panels] > .ui-tab-panel")
    assert [panel.attributes.get("data-ui-mode") for panel in outer] == ["simulation", "explanation", "quiz"]
    inner = [panel for panel in tree.css(".ui-tab-panel") if panel not in outer]
    assert inner and all("data-ui-mode" not in panel.attributes for panel in inner)


def test_shared_display_rules_keep_choice_rows_and_param_gaps_out_of_core_css():
    studio = sourceslib.css_source("studio.css")
    assert ".ui-choice-nav{" in studio and "gap:8px" in studio
    assert ".ui-studio-row>label,.ui-studio-row label{display:inline-flex;align-items:center;gap:8px" in studio
    assert "--ui-font:Meiryo" in themelib.core_css() and "--ui-font:Meiryo" in sourceslib.bundled_css()
    assert themelib.core_css().count("--ui-font:") == 1
    assert ".ui-choice-nav{" not in themelib.core_css()
    assert len(themelib.core_css()) < 8530   # plus the opt-in .ui-stagger/.ui-clamp/.ui-hint/.ui-ident-name rules and #971 alpha tokens (tests/test_tooling.py)


def test_quiz_multi_text_projection_and_round_trip():
    spec = {"id": "four-formats", "questions": [
        {"kind": "multi", "question": "偶数は？", "choices": ["2", "3", "4"],
         "answer": [2, 0], "explain": "2 と 4", "model": "integer"},
        {"kind": "text", "question": "記号は？", "answer": '<A & "B">',
         "explain": "文字列の一致"},
    ]}
    original = copy.deepcopy(spec)
    normalized = quiz.quiz_validate(spec)
    assert normalized["questions"][0]["answer"] == [0, 2]
    assert spec == original
    assert quiz.quiz_validate(normalized) == normalized
    html = quiz.quiz_html(spec)
    assert html.count('type="checkbox"') == 3
    assert 'data-quiz-answer="[0,2]"' in html
    assert 'data-quiz-text' in html
    assert normalized["questions"][1]["answer"] == ['<A & "B">']
    assert r'data-quiz-answer="[&quot;&lt;A &amp; \&quot;B\&quot;&gt;&quot;]"' in html
    assert '<A & "B">' not in html
    assert "A. 2 / C. 4" in html
    assert quiz.quiz_html(quiz.quiz_load(json.dumps(spec))) == html


@pytest.mark.parametrize("question", [
    {"kind": "multi", "choices": ["a", "b"], "answer": answer}
    for answer in ([], [0, 0], [True], [2], [-1], "0", [0.0], [[0]])
] + [
    {"kind": "text", "answer": answer}
    for answer in (None, "", " ", "one\ntwo", 7, [], ["a", "a"], ["a", 1], "x" * 1001)
] + [
    {"kind": "text", "answer": "a", field: value}
    for field, value in (("choices", ["a", "b"]), ("tolerance", 0), ("unit", "m"))
])
def test_quiz_multi_text_invalid(question):
    with pytest.raises(ValueError):
        quiz.quiz_html({"id": "bad", "questions": [{
            "question": "Q", "explain": "E", **question}]})

def test_quiz_text_alternatives_preserve_order_and_exact_spelling():
    q = {"kind": "text", "question": "Q", "answer": ["λ", "lambda"], "explain": "E"}
    spec = {"id": "aliases", "questions": [q]}
    assert quiz.quiz_validate(spec)["questions"][0]["answer"] == ["λ", "lambda"]
    assert "λ / lambda" in quiz.quiz_html(spec)
