"""🎨 薄色はalpha()派生、未対応環境はcolor-mixフォールバックの契約テスト。"""
from pswlib import sources as sourceslib
from pswlib.chrome import READ_MARK_RULES
from pswlib.document import document_css
from pswlib.workshop_figures import _STYLE


def test_thin_colours_derive_with_alpha_after_color_mix_fallback():
    tokens = sourceslib.css_source("tokens.css")
    for name, ground, pct in (("--ui-accent-18", "--ui-accent", "18%"),
                              ("--ui-fg-8", "--ui-fg", "8%"),
                              ("--ui-fg-32", "--ui-fg", "32%"),
                              ("--ui-bg-60", "--ui-bg", "60%"),
                              ("--ui-muted-18", "--ui-muted", "18%")):
        fallback = f"{name}:color-mix(in srgb,var({ground}) {pct},transparent)"
        derived = f"{name}:alpha(from var({ground}) / {pct})"
        assert fallback in tokens and derived in tokens
        assert tokens.index(fallback) < tokens.index("@supports(color:alpha(from red / 50%))")
        assert tokens.index(derived) > tokens.index("@supports(color:alpha(from red / 50%))")
    for sheet, token in (("components.css", "--ui-accent-18"), ("parts.css", "--ui-fg-32"),
                         ("studio-pages.css", "--ui-fg-8"), ("studio-pages.css", "--ui-bg-60"),
                         ("tool-screens.css", "--ui-muted-18")):
        assert f"var({token},color-mix(" in sourceslib.css_source(sheet), sheet
    for fragment in (READ_MARK_RULES, document_css(), _STYLE):
        assert fragment.index("color-mix(") < fragment.index("@supports(color:alpha(from red / 50%))")
        assert "alpha(from var(--ui-" in fragment
