"""Regression tests for the generic quiz and simulation/explanation/quiz mode panels."""
import copy
from pathlib import Path

import pytest

import pysaiyanweboo as ui
from support import blueprobe

ROOT = Path(__file__).resolve().parents[1]
SPEC = {"id": "affine", "title": "計算クイズ", "questions": [
    {"question": "Var(Y) は？", "choices": ["5", "20", "107"],
     "answer": 1, "hints": ["定数の加算に注目", "分散は a² 倍"],
     "explain": "2² × 5 = 20"},
    {"kind": "number", "question": "<script>alert(1)</script>", "answer": 9.8,
     "tolerance": 0.05, "unit": "m/s²", "hint": "地球表面",
     "explain": "およそ 9.8", "model": "free-fall"},
]}


def test_quiz_page_and_component_share_question_markup():
    original = copy.deepcopy(SPEC)
    html = ui.quiz_html(SPEC)
    assert SPEC == original
    assert html.count('data-quiz-kind=') == 2
    assert html.count('type="radio"') == 3
    assert 'data-quiz-number' in html and 'data-quiz-tolerance="0.05"' in html
    assert 'data-quiz-model="free-fall"' in html
    assert 'data-quiz-explain-slot' in html
    assert '<script>alert(1)</script>' not in html and '&lt;script&gt;' in html
    assert 'data-quiz-controls hidden' in html
    parts = ui.component_parts("quiz", SPEC)
    assert parts["html"] == html and "function bindQuiz" in parts["js"]
    assert "function setProgress(" in parts["js"]
    assert ui.quiz_css() in parts["css"] and ui.quiz_css() not in ui.bundled_css()
    page = ui.page_document({"schema": ui.PAGE_SCHEMA, "title": "Example", "blocks": [
        {"type": "quiz", **SPEC}]})
    assert html in page and page.count("function bindQuiz(") == 1
    tree = blueprobe.HtmlTree(html)
    assert tree.css("[data-quiz-explain-slot]")
    assert tree.css("[data-quiz-hint-text]")


def test_quiz_load_reads_json_and_toon():
    loaded = ui.quiz_load((ROOT / "tests/fixtures/quiz_affine.toon").read_text(encoding="utf-8"))
    assert loaded["id"] == "affine" and loaded["questions"][1]["kind"] == "number"
    assert ui.quiz_html(loaded) == ui.quiz_html({
        "id": "affine", "title": "計算クイズ", "questions": [
            {"question": "Var(Y) は？", "choices": ["5", "20", "107"], "answer": 1,
             "hints": ["定数の加算に注目", "分散は a² 倍"], "explain": "2² × 5 = 20"},
            {"kind": "number", "question": "g は？", "answer": 9.8, "tolerance": 0.05,
             "unit": "m/s²", "hint": "地球表面", "explain": "およそ 9.8", "model": "free-fall"},
        ]})
    assert ui.quiz_load('{"id":"n","questions":[{"question":"1+1?","choices":["1","2"],"answer":1,"explain":"2"}]}')["id"] == "n"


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
        ui.quiz_html(spec)


def test_mode_panels_mount_the_three_regions_without_a_script():
    html = ui.mode_panels_html({
        "simulation": "<p>run</p>", "explanation": "<p>note</p>", "quiz": ui.quiz_html(SPEC),
    }, id="lab")
    assert 'data-ui-mode-panels' in html
    assert html.count('data-ui-mode="simulation"') == 1
    assert 'data-ui-mode="explanation"' in html and 'data-ui-mode="quiz"' in html
    assert "シミュレーション" in html and "解説" in html and "クイズ" in html
    parts = ui.component_parts("mode-panels", {
        "simulation": "<p>run</p>", "explanation": "<p>note</p>", "quiz": "<p>ask</p>"}, id="lab")
    assert parts["js"] == "" and ui.mode_panels_css() in parts["css"]
    assert ui.quiz_css() not in ui.bundled_css() and ".ui-mode-panels{" not in ui.bundled_css()
    page = ui.page_document({"schema": ui.PAGE_SCHEMA, "title": "Lab", "blocks": [{
        "type": "mode-panels", "id": "lab", "panels": [
            {"mode": "simulation", "blocks": [{"type": "text", "text": "run"}]},
            {"mode": "explanation", "blocks": [{"type": "text", "text": "note"}]},
            {"mode": "quiz", "blocks": [{"type": "quiz", **SPEC}]},
        ]}]})
    assert 'data-ui-mode="quiz"' in page and "function bindQuiz(" in page
    assert page.count(ui.tabs_css()) == 1
    with pytest.raises(ValueError):
        ui.mode_panels_html({"simulation": "", "quiz": ""}, id="lab")
    with pytest.raises(ValueError):
        ui.page_document({"schema": ui.PAGE_SCHEMA, "title": "Lab", "blocks": [{
            "type": "mode-panels", "id": "lab", "panels": [
                {"mode": "simulation", "blocks": []}, {"mode": "quiz", "blocks": []}]}]})


@pytest.mark.parametrize("host", ["simulation", "explanation", "quiz"])
def test_mode_panels_keep_direct_modes_when_tabs_are_nested(host):
    nested = ui.tabs_html([("A", "<p>A</p>"), ("B", "<p>B</p>")], id="nested")
    panels = {"simulation": "<p>S</p>", "explanation": "<p>E</p>", "quiz": "<p>Q</p>"}
    panels[host] = nested
    html = ui.mode_panels_html(panels, id="lab")
    tree = blueprobe.HtmlTree(html)
    outer = tree.css("[data-ui-mode-panels] > .ui-tab-panel")
    assert [panel.attributes.get("data-ui-mode") for panel in outer] == ["simulation", "explanation", "quiz"]
    inner = [panel for panel in tree.css(".ui-tab-panel") if panel not in outer]
    assert inner and all("data-ui-mode" not in panel.attributes for panel in inner)


def test_shared_display_rules_keep_choice_rows_and_param_gaps_out_of_core_css():
    studio = ui.css_source("studio.css")
    assert ".ui-choice-nav{" in studio and "gap:8px" in studio
    assert ".ui-studio-row>label,.ui-studio-row label{display:inline-flex;align-items:center;gap:8px" in studio
    assert "--ui-font:Meiryo" in ui.core_css() and "--ui-font:Meiryo" in ui.bundled_css()
    assert ui.core_css().count("--ui-font:") == 1
    assert ".ui-choice-nav{" not in ui.core_css()
    assert len(ui.core_css()) < 6150
