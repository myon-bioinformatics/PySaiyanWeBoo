"""Contract tests for CSS alpha() derived tokens and color-mix fallbacks (#971)."""
from __future__ import annotations

from pathlib import Path
import re
import unittest

from pswlib import chrome, document, site, workbench, workshop_figures

ROOT = Path(__file__).resolve().parents[1]
SUPPORTS = "@supports (color:alpha(from red / 50%))"
TRANSPARENT_MIX = re.compile(r"color-mix\([^;}\n]+?transparent\)")


class AlphaTokenContractTests(unittest.TestCase):
    def test_tokens_css_defines_derived_tokens_with_fallback_before_supports(self):
        tokens = (ROOT / "pswlib/assets/tokens.css").read_text(encoding="utf-8")
        expected = {
            "--ui-accent-18": ("var(--ui-accent)", "18%"),
            "--ui-fg-8": ("var(--ui-fg)", "8%"),
            "--ui-fg-32": ("var(--ui-fg)", "32%"),
            "--ui-bg-60": ("var(--ui-bg)", "60%"),
            "--ui-muted-18": ("var(--ui-muted)", "18%"),
        }
        scope = ":root,body[data-ui-theme]{"
        self.assertIn(scope, tokens)
        self.assertIn(SUPPORTS + "{:root,body[data-ui-theme]{", tokens)
        fallback_pos = tokens.index(scope)
        supports_pos = tokens.index(SUPPORTS)
        self.assertLess(fallback_pos, supports_pos)
        fallback_block = tokens[fallback_pos:supports_pos]
        supports_block = tokens[supports_pos:]
        for name, (base, pct) in expected.items():
            self.assertIn(f"{name}:color-mix(in srgb,{base} {pct},transparent)", fallback_block)
            self.assertIn(f"{name}:alpha(from {base} / {pct})", supports_block)

    def test_asset_usages_reference_derived_tokens_with_fallback(self):
        cases = (
            ("pswlib/assets/components.css", "var(--ui-accent-18,color-mix(in srgb,var(--ui-accent) 18%,transparent))"),
            ("pswlib/assets/parts.css", "var(--ui-fg-32,color-mix(in srgb,var(--ui-fg) 32%,transparent))"),
            ("pswlib/assets/studio-pages.css", "var(--ui-fg-8,color-mix(in srgb,var(--ui-fg) 8%,transparent))"),
            ("pswlib/assets/studio-pages.css", "var(--ui-bg-60,color-mix(in srgb,var(--ui-bg) 60%,transparent))"),
            ("pswlib/assets/tool-screens.css", "var(--ui-muted-18,color-mix(in srgb,var(--ui-muted) 18%,transparent))"),
        )
        for rel, needle in cases:
            with self.subTest(file=rel, needle=needle):
                self.assertIn(needle, (ROOT / rel).read_text(encoding="utf-8"))

    def test_standalone_fragments_keep_fallback_before_supports_alpha(self):
        cases = (
            (chrome.READ_MARK_RULES,
             "background-color:color-mix(in srgb,var(--ui-accent) 22%,transparent)",
             f"{SUPPORTS}{{::highlight(pswb-read-sentence){{background-color:alpha(from var(--ui-accent) / 22%)}}}}"),
            (document.document_css(),
             "background:color-mix(in srgb,var(--ui-panel,#f2f2f2) 55%,transparent)",
             f"{SUPPORTS}{{.ui-document tbody tr:nth-child(even){{background:alpha(from var(--ui-panel,#f2f2f2) / 55%)}}}}"),
            (workshop_figures._STYLE,
             "background:color-mix(in srgb,var(--ui-workshop-tone,#617083) 18%,transparent)",
             f"{SUPPORTS}{{.ui-workshop-boxes i{{background:alpha(from var(--ui-workshop-tone,#617083) / 18%)}}}}"),
        )
        for css, fallback, override in cases:
            with self.subTest(fallback=fallback):
                self.assertIn(fallback, css)
                self.assertIn(override, css)
                self.assertLess(css.index(fallback), css.index(override))
        self.assertLess(
            workshop_figures._STYLE.index(SUPPORTS),
            workshop_figures._STYLE.index(".ui-workshop-boxes i[data-empty]{border-style:dashed;background:transparent}"),
        )

    def test_no_unmigrated_transparent_color_mix_in_pswlib_assets(self):
        assets_dir = ROOT / "pswlib/assets"
        for path in sorted(assets_dir.rglob("*.css")):
            if path.name == "tokens.css":
                continue
            text = path.read_text(encoding="utf-8")
            for match in TRANSPARENT_MIX.finditer(text):
                prefix = text[max(0, match.start() - 32):match.start()]
                self.assertRegex(
                    prefix,
                    r"var\(--ui-[a-z]+-\d+,$",
                    f"{path.relative_to(ROOT)} has unmigrated transparent color-mix: {match.group(0)}",
                )

    def test_generated_outputs_match_canonical_builders_and_include_alpha_tokens(self):
        ui_html = (ROOT / "ui.html").read_text(encoding="utf-8")
        style_css = (ROOT / "workbench/style.css").read_bytes()
        self.assertEqual(ui_html, site.example_pages()["ui.html"])
        self.assertEqual(style_css, workbench.workbench_static_assets()["style.css"])
        for name, text in (("ui.html", ui_html), ("workbench/style.css", style_css.decode("utf-8"))):
            with self.subTest(artifact=name):
                self.assertIn("--ui-accent-18:color-mix(in srgb,var(--ui-accent) 18%,transparent)", text)
                self.assertIn(SUPPORTS + "{:root,body[data-ui-theme]{", text)


if __name__ == "__main__":
    unittest.main()
