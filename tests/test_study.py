"""Regression tests for the generic study component, no domain data."""
import copy

import pytest

import pysaiyanweboo as ui
from pswlib import components as componentslib  # #710: split out of pysaiyanweboo.py
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import study_media as studylib  # 📖 #710: study cards, mode panels and the media timeline live in pswlib/study_media.py
from support import blueprobe


SPEC = {"id": "affine", "title": "計算演習", "questions": [
    {"question": "Var(Y) は？", "choices": ["5", "20", "107"],
     "answer": 1, "example": "Var(X)=5\n\nY=2X+100",
     "formula": "Var(aX+b)=a² Var(X)", "hint": "定数項は？",
     "explain": "2² × 5 = 20", "bound": "分散は非負"},
    {"question": "<script>alert(1)</script>", "choices": ["< 0", "≥ 0"],
     "answer": 1, "explain": "二乗の平均は非負"},
]}


def test_study_page_and_component_share_question_markup():
    original = copy.deepcopy(SPEC)
    html = studylib.study_html(SPEC)
    assert SPEC == original
    assert html.count('data-study-answer=') == 2
    assert html.count('type="radio"') == 5
    assert 'name="ui-study-affine-1"' in html and 'name="ui-study-affine-2"' in html
    assert "Var(aX+b)=a² Var(X)" in html and "Y=2X+100</p>" in html
    assert '<script>alert(1)</script>' not in html and '&lt;script&gt;' in html
    assert '<details data-study-solution>' in html
    assert 'data-study-controls hidden' in html
    parts = componentslib.component_parts("study", SPEC)
    assert parts["html"] == html and "function bindStudy" in parts["js"]
    assert "function pagerSet(" in parts["js"]
    assert "data-ui-pager=" not in html and "data-study-nav" not in html
    assert "min-height:44px" in parts["css"]
    page = pagelib.page_document({"schema": pagelib.PAGE_SCHEMA, "title": "Example", "blocks": [
        {"type": "study", **SPEC}]})
    assert html in page and page.count("function bindStudy(") == 1
    assert "function setProgress(" in page
    assert page.count("function bindPager(") == 1
    assert page.count("function pagerSet(") == 1


@pytest.mark.parametrize("change", [
    lambda s: s.update(id="x\"><script>"),
    lambda s: s.update(questions=[]),
    lambda s: s.update(page_size=0),
    lambda s: s.update(page_size=True),
    lambda s: s.update(page_size=201),
    lambda s: s["questions"][0].update(answer=True),
    lambda s: s["questions"][0].update(answer=3),
    lambda s: s["questions"][0].update(choices=["same", " same "]),
    lambda s: s["questions"][0].update(formula={"html": "<b>x</b>"}),
    lambda s: s["questions"][0].update(extra="unknown"),
])
def test_study_rejects_invalid_spec(change):
    spec = copy.deepcopy(SPEC)
    change(spec)
    with pytest.raises(ValueError):
        studylib.study_html(spec)


def test_study_page_size_is_optional_and_does_not_hide_static_questions():
    assert studylib.study_validate(SPEC)["page_size"] == 10
    html = studylib.study_html({**SPEC, "page_size": 1})
    assert 'data-study-page-size="1"' in html
    assert html.count('class="ui-card ui-study-card"') == 2
    assert 'data-study-nav hidden' in html
    assert 'data-ui-pager-count="2"' in html
    tree = blueprobe.HtmlTree(html)
    assert tree.css("[data-study-page-size]")
    assert not any(tree.css(f"[{name}]") for name in ("data-study-next", "data-study-prev", "data-study-page"))
    assert 'data-study-empty hidden' in html
    page = pagelib.page_document({"schema": pagelib.PAGE_SCHEMA, "title": "Example", "blocks": [
        {"type": "study", **SPEC, "page_size": 1}]})
    assert html in page


def test_study_coexists_with_static_blocks_without_entering_static_fences():
    summary = {"type": "accordion", "items": [{"text": "確認", "blocks": [
        {"type": "progress", "id": "reading", "label": "読み進み", "value": 1, "maximum": 2},
        {"type": "stats", "items": [["問題数", 2]]},
    ]}]}
    study = {"type": "study", **SPEC}
    fragment = pagelib.page_fragment([summary])
    page = pagelib.page_document({"schema": pagelib.PAGE_SCHEMA, "title": "Example",
                             "blocks": [summary, study]})
    assert fragment in page and studylib.study_html(SPEC) in page
    assert page.count(sourceslib.css_source("busy.css")) == 1
    assert page.count("function bindStudy(") == 1
    with pytest.raises(ValueError, match="static"):
        pagelib.page_fragment([{"type": "accordion", "items": [{"text": "確認", "blocks": [study]}]}])
