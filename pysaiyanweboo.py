"""Dependency-free static HTML wrapper (Python 3.12+).

Text is escaped by default. HTML and CSS supplied explicitly are trusted source,
not sanitized user input. Rendering never fetches assets. JavaScript is omitted
by default; callers may opt in to local module script links. External library
acquisition and ESM assembly belong to the reviewed MAKIMONO build.
"""

import argparse, base64, hashlib, json, random, sys, urllib.error, urllib.request
from pathlib import Path; from typing import Any







# 📦 #710: -I/-P (Python 3.11+) leaves the script directory off sys.path, so name the directory holding this file and pswlib/
if (_here := str(Path(__file__).resolve().parent)) not in sys.path:
    sys.path.insert(0, _here)
from pswlib.assets import asset_text
from pswlib import page as pagelib
from pswlib import guide as guidelib
from pswlib import runbook as runbooklib
from pswlib import theme as themelib
from pswlib.theme import CANDIDATE_THEMES, PARTS_THEMES, THEMES, core_css
from pswlib.bundles import check_bundle, shared_scripts, sri, write_bundle


# The command line speaks in icons first (like the pages): a glyph leads each option's help and each human line on stderr.
# Machine output (stdout JSON/HTML, the `listening` line) is untouched, and a stream that cannot show a glyph (an old code page) gets the plain words.
CLI_ICONS = json.loads(asset_text("cli-icons.json"))


def _cli_glyph(glyph: str, stream: Any = None) -> str:
    """``glyph`` and a space, or nothing when the stream's encoding cannot write it."""
    encoding = getattr(stream or sys.stderr, "encoding", None)
    try:
        glyph.encode(encoding if isinstance(encoding, str) else "utf-8")
    except (UnicodeError, LookupError):
        return ""
    return glyph + " "


def _say(glyph: str, text: str) -> None:
    """One human line on stderr: ⛔ a refusal, ⚠️ something skipped, ❌ a failed test."""
    print(_cli_glyph(glyph) + text, file=sys.stderr)


class _IconParser(argparse.ArgumentParser):
    def error(self, message: str) -> Any:                                    # argparse's own line, led by ⛔ (callers that look for "error:" still find it)
        self.print_usage(sys.stderr)
        self.exit(2, f"{_cli_glyph('⛔')}{self.prog}: error: {message}\n")


# --- Example data as Python (no examples/ files): specs the tools and pages use; `--example NAME` prints one as JSON ----------

from pswlib import parts as partslib


def _write_utf8_stdout(text: str) -> None:
    if hasattr(sys.stdout, "buffer"):
        sys.stdout.buffer.write(text.encode("utf-8"))
    else:
        sys.stdout.write(text)


def _register_brand_theme(path: Path) -> str:
    brand = json.loads(path.read_text(encoding="utf-8"))
    name = str(brand["name"])
    themelib.theme_css(name, dict(brand["tokens"]))
    return name


def _overlay_model_main(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    if not (args.site and args.overlay and args.output_dir):
        parser.error("--overlay-model requires --site, --overlay and --output-dir")
    allowed = {"overlay_model", "site", "guide_dir", "overlay", "overlay_root", "output_dir"}
    conflicts = [action.option_strings[-1] for action in parser._actions if action.option_strings and action.dest not in allowed
                 and getattr(args, action.dest, action.default) != action.default]
    if conflicts:
        parser.error("--overlay-model cannot be combined with " + ", ".join(conflicts))
    if args.command:
        parser.error("unexpected arguments: " + " ".join(args.command))
    if args.guide_dir and (args.guide_dir.startswith("/") or ".." in Path(args.guide_dir).parts):
        parser.error("--guide-dir is a folder inside --site")
    root = args.overlay_root or args.site
    actual = args.site / args.guide_dir / "index.html"
    if args.overlay_model.resolve().is_relative_to(root.resolve()) or args.output_dir.resolve().is_relative_to(root.resolve()):
        parser.error("the saved model and overlay output must be outside the public site")
    if not actual.resolve().is_relative_to(root.resolve()):
        parser.error("--site must be inside --overlay-root")
    try:
        model = args.overlay_model.read_text(encoding="utf-8")
        if not model.strip():
            parser.error("--overlay-model must not be empty")
        if not actual.is_file():
            parser.error("--site must contain the already built index.html")
        found = guidelib.guide_overlay(model, actual, site_root=root, output_dir=args.output_dir)
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    for path in [*sorted(args.output_dir.glob("overlay-*.png")), args.output_dir / "overlay.md"]:
        print(path)
    for line in found:
        _say("🧪", line)
    return 1 if found and args.overlay == "strict" else 0


def _page_main(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    if args.site:                                           # 📘 the whole guide under DIR, as the Pages workflow builds it
        try:
            if args.brand:
                _register_brand_theme(args.brand)
            if args.overlay and not args.output_dir:
                parser.error("--overlay needs --output-dir")
            for path in guidelib.guide_site(args.page, args.site, dir=args.guide_dir, repository=args.repository, features=args.features or None,
                                   features_config=args.features_config, layouts=json.loads(args.layouts.read_text(encoding="utf-8")) if args.layouts else None,
                                   log=sys.stderr, hosted_modules=args.hosted_modules, overlay=args.output_dir if args.overlay else None,
                                   overlay_root=args.overlay_root, model_output=args.model_output):
                print(path)
        except (OSError, ValueError, KeyError, TypeError, SyntaxError) as exc:
            parser.error(str(exc))
        off = [line for line in (args.output_dir / "overlay.md").read_text(encoding="utf-8").splitlines() if line.startswith("- ")] if args.overlay else []
        for line in off:
            _say("🧪", line[2:])
        return 1 if off and args.overlay == "strict" else 0
    try:
        spec = guidelib._spec_file(args.page)
        if args.brand:
            _register_brand_theme(args.brand)
        layouts = json.loads(args.layouts.read_text(encoding="utf-8")) if args.layouts else None
        if args.features_config:
            if args.features:
                parser.error("--features-config cannot be combined with --features")
            config = guidelib._spec_file(args.features_config)
            spec = guidelib._put_features(spec, guidelib._feature_config_sections(config), source_key=args.features_config.name)
        for module in args.features:
            spec = guidelib.add_features(spec, module)
        if args.run_steps:
            spec = runbooklib.run_steps(spec, cwd=Path.cwd(), log=sys.stderr)
        if args.home_screen:
            spec, files = guidelib.home_screen(spec, args.home_screen)
            if args.page.suffix == ".toon":                         # 📜 the spec is written back in the language it was read in
                import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
                from ironlib.json_structure import dump_toon
                written = dump_toon(spec)
            else:
                written = json.dumps(spec, ensure_ascii=False, indent=2) + "\n"
            for name, data in {**files, args.page.name: written.encode("utf-8")}.items():
                (args.home_screen / name).write_bytes(data)
        page = pagelib.page_document(spec, layouts=layouts)
        sys.stdout.write(pagelib.add_back_nav(page, args.repository, chrome=True) if args.repository else page)
    except (OSError, ValueError, KeyError, TypeError, SyntaxError) as exc:
        parser.error(str(exc))
    return 0


def _bundle_main(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    try:
        brand = None
        if args.brand:
            spec = json.loads(args.brand.read_text(encoding="utf-8"))
            brand = (str(spec["name"]), dict(spec["tokens"]))
        extra = args.extra_css.read_text(encoding="utf-8") if args.extra_css else ""
        layouts = json.loads(args.layouts.read_text(encoding="utf-8")) if args.layouts else None
        options = {"theme": args.theme, "brand": brand, "extra_css": extra, "layouts": layouts}
        if args.bundle:
            fields = write_bundle(args.bundle, note=args.note, **options)
            sys.stdout.write(f"{args.bundle} commit={fields['commit'][:8]} sha256={fields['sha256'][:8]}\n")
        problems = check_bundle(args.bundle_check, **options) if args.bundle_check else []
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    for problem in problems:
        sys.stderr.write(problem + "\n")
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = _IconParser(description=__doc__)
    parser.add_argument("--title", default="PySaiyanWeBoo", help="page title (default %(default)s)")
    parser.add_argument("--theme", choices=THEMES + CANDIDATE_THEMES, default="modern", help="theme (default %(default)s)")
    parser.add_argument("--css", type=Path, help="trusted CSS file to embed")
    parser.add_argument("--catalog", type=Path, metavar="FILE",
                        help="print a script-free page for a pswb-catalog/1 JSON spec and exit")
    parser.add_argument("--parts", action="store_true", help="print the parts × themes × layouts page (see parts_document; --brand adds a registered theme) and exit")
    parser.add_argument("--page", type=Path, metavar="FILE",
                        help="print a self-contained page for a pswb-page/1 JSON spec, or 📜 TOON when FILE ends in .toon (see page_document; --brand registers its theme, --layouts adds presets) and exit")
    parser.add_argument("--repository", metavar="OWNER/REPO", help="with --page: put the way back first — 🏠 the owner's portfolio · 🐙 the repository (see back_nav_html)")
    parser.add_argument("--home-screen", type=Path, metavar="DIR", help="with --page: 🏠 read the spec's icon under DIR and write icon-180/192/512.png, the manifest and the spec with home (Base64 cache) there (see home_screen)")
    parser.add_argument("--features", type=Path, action="append", default=[], metavar="FILE", help="with --page: 🧩 add every CLI command and public name of this Python file to the 機能一覧 tab (repeatable; see add_features)")
    parser.add_argument("--features-config", type=Path, metavar="FILE",
                        help="with --page: JSON list (📜 TOON for *.toon) of Python sources and required CLI invocations")
    parser.add_argument("--guide-dir", default="", help="guide subdirectory inside --site")
    parser.add_argument("--hosted-modules", action="store_true", help="with --page and --site: publish and import the guide's runbook modules")
    parser.add_argument("--run-steps", action="store_true", help="with --page: 🤖 run the runbook steps marked run: true here first and show what came out (see run_steps)")
    parser.add_argument("--model-output", type=Path, metavar="FILE", help="with --page and --site: save the effective guide model HTML outside the public site without a browser, for --overlay-model after later builds")
    parser.add_argument("--overlay-model", type=Path, metavar="FILE", help="with --site, --overlay and --output-dir: compare the existing index.html to this saved model without regenerating the guide or its assets")
    parser.add_argument("--overlay", choices=("report", "strict"), help="with --page or --overlay-model, --site and --output-dir: 🧪 lay the guide's 型 over the built guide (see guide_model, page_overlay) and write overlay-<width>.png and overlay.md there; strict exits 1 where they do not lie on each other, report only says so")
    parser.add_argument("--overlay-root", type=Path, metavar="DIR", help="with --overlay or --model-output: public root served by BrowserTestKit (default: --site); --site may be a guide subdirectory inside it, while the saved model stays outside")
    parser.add_argument("--component", metavar="NAME", help="print one component of COMPONENTS (a page by default; --part html, css, js or json)."
                        " A spec comes from --spec FILE (- for stdin), keyword arguments from --set KEY=VALUE (JSON values, else text); --component list names them")
    parser.add_argument("--spec", type=Path, metavar="FILE", help="with --component: the spec, the builder's first argument (- reads stdin)")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="with --component: one keyword argument for the builder")
    parser.add_argument("--part", choices=("page", "html", "css", "js", "json"), default="page", help="with --component: what to print (default %(default)s)")
    parser.add_argument("--example", metavar="NAME", help="print one example spec as JSON and exit (including catalog-report, catalog-projects)")
    parser.add_argument("--btk-adapter", metavar="ID", help="print one BrowserTestKit platform adapter (btk-platform-adapter/1) as JSON and exit; `list` names them")
    parser.add_argument("--url", metavar="URL", help="with --btk-adapter: the address of the page to check (default: the local example server)")
    parser.add_argument("--site", type=Path, metavar="DIR",
                        help="write the example pages, the front page (ui.html), js/ and examples/*.json under DIR and exit;"
                             " with --page: 📘 the repository's guide under DIR (index.html, guide.page.json, icons), decided as CI does (see guide_site)")
    parser.add_argument("--theme-wall", type=int, metavar="N",
                        help="print a page showing N seeded random themes side by side and exit")
    parser.add_argument("--css-bundle", action="store_true",
                        help="embed every PSWB stylesheet and theme (see bundled_css) in the page")
    bundle = parser.add_argument_group("📦 consumer stylesheet (see write_bundle, check_bundle)")
    bundle.add_argument("--bundle", type=Path, metavar="FILE", help="write core_css(--theme) + --brand + --extra-css to FILE under a provenance header and exit")
    bundle.add_argument("--bundle-check", type=Path, metavar="FILE", help="exit 1 if FILE is not what --bundle would write now")
    bundle.add_argument("--brand", type=Path, metavar="FILE", help="with --bundle, --bundle-check, --page or --parts: a JSON {\"name\": ..., \"tokens\": {\"--ui-bg\": ...}} palette")
    bundle.add_argument("--extra-css", type=Path, metavar="FILE", help="with --bundle or --bundle-check: the consumer's own rules appended after the theme")
    bundle.add_argument("--layouts", type=Path, metavar="FILE", help="with --bundle, --bundle-check or --page: a pswb-layout-presets/1 JSON (python -S pysaiyanweboo.py --example page-layouts) made switchable")
    bundle.add_argument("--note", default="", help="with --bundle: one line kept in the header (who generated it)")
    bundle.add_argument("--check-theme", type=Path, metavar="FILE", help="exit 1 listing why the --brand-shaped JSON palette in FILE would not read (see check_theme)")
    parser.add_argument("--asset-base", help="with --with-scripts: local directory whose js/ holds the shared modules (HTTPS is rejected)")
    parser.add_argument(
        "--with-scripts",
        nargs="*",
        metavar="NAME",
        help="opt-in shared JS module names under js/ (requires local --asset-base; default ui.js)",
    )
    parser.add_argument("--embed-ui", action="store_true", help="embed the built-in ui.js ES module")
    parser.add_argument("--module-mode", choices=("inline", "data"), default="inline", help="how --embed-ui carries the module (default %(default)s)")
    parser.add_argument("--trusted-html", action="store_true", help="interpret stdin as authored HTML, not user text")
    parser.add_argument("--sri", type=Path, metavar="FILE",
                        help="print the sha384 SRI and SHA-256 hex of FILE (for pinning a new asset) and exit")
    parser.add_argument("--output-dir", type=Path, metavar="DIR", help="with --overlay or --overlay-model: where its pictures and overlay.md go")
    studio = parser.add_argument_group("🖌️ image studio (see studio_render, studio_png_payload)")
    studio.add_argument("--studio-render", type=Path, metavar="FILE", help="check an ironmate-image-studio/1 scene and print it as SVG (or --format json); exit 2 on an invalid scene")
    studio.add_argument("--studio-base64", type=Path, metavar="FILE", help="print a PNG file as Base64 for hand-off (--data-uri for a data URI); a non-PNG is exit 2")
    studio.add_argument("--format", choices=("svg", "json"), default="svg", help="with --studio-render: SVG (default) or the checked scene as JSON")
    studio.add_argument("--scale", type=float, default=1, metavar="N", help="with --studio-render: output scale 0.25 to 8 (default 1)")
    studio.add_argument("--data-uri", action="store_true", help="with --studio-base64: print data:image/png;base64,... instead of the bare Base64")
    studio.add_argument("-o", "--output", type=Path, metavar="FILE", help="with the --studio-* options: write here instead of stdout (refuses to overwrite)")
    studio.add_argument("--force", action="store_true", help="with --output: replace an existing file")
    parser.add_argument("command", nargs="*", help=argparse.SUPPRESS)
    for action in parser._actions:                                           # the icon table above leads each option's help
        glyph = CLI_ICONS.get(action.dest)
        if glyph and action.help and action.help is not argparse.SUPPRESS:
            action.help = _cli_glyph(glyph, sys.stdout) + action.help
    args = parser.parse_args(argv)
    if args.model_output is not None and (not (args.page and args.site) or args.overlay_model is not None):
        parser.error("--model-output requires --page and --site, without --overlay-model")
    if args.overlay_model is not None:
        return _overlay_model_main(parser, args)
    if args.overlay and not (args.page and args.site):
        parser.error("--overlay requires --page and --site, or --overlay-model")
    if args.studio_render or args.studio_base64:
        from pswlib.studio import _studio_main   # 🖌️ #717: the studio lives in pswlib/studio.py

        return _studio_main(parser, args)
    if args.command:
        parser.error("unexpected arguments: " + " ".join(args.command))
    if args.parts:
        try:
            themes = list(PARTS_THEMES)
            if args.brand:
                themes.append(_register_brand_theme(args.brand))
            sys.stdout.write(partslib.parts_document(themes=themes))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.error(str(exc))
        return 0
    if args.hosted_modules and not (args.page and args.site):
        parser.error("--hosted-modules requires --page and --site")
    if args.overlay_root is not None and not (args.page and args.site and (args.overlay or args.model_output)):
        parser.error("--overlay-root requires --page, --site and --overlay or --model-output")
    if args.page:
        return _page_main(parser, args)
    if args.check_theme:
        try:
            spec = json.loads(args.check_theme.read_text(encoding="utf-8"))
            problems = themelib.check_theme(dict(spec["tokens"] if "tokens" in spec else spec))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.error(str(exc))
        for problem in problems:
            sys.stderr.write(problem + "\n")
        return 1 if problems else 0
    if args.bundle or args.bundle_check:
        return _bundle_main(parser, args)
    if args.sri:
        try:
            raw = args.sri.read_bytes()
        except OSError as exc:
            parser.error(str(exc))
        sys.stdout.write(f"{sri(raw)}\nsha256 {hashlib.sha256(raw).hexdigest()}\n")
        return 0
    if args.component:
        try:
            result = componentslib._component_main(args)
        except (OSError, ValueError, TypeError) as exc:
            parser.error(str(exc))
        _write_utf8_stdout(result)
        return 0
    if args.example:
        try:
            result = json.dumps(sitelib.example_data(args.example), ensure_ascii=False, indent=2) + "\n"
            _write_utf8_stdout(result)
        except ValueError as exc:
            parser.error(str(exc))
        return 0
    if args.btk_adapter:
        try:
            sys.stdout.write("\n".join(sorted(btkadapterlib.BTK_ADAPTERS)) + "\n" if args.btk_adapter == "list"
                             else json.dumps(btkadapterlib.btk_adapter(args.btk_adapter, args.url), ensure_ascii=False, indent=2) + "\n")
        except ValueError as exc:
            parser.error(str(exc))
        return 0
    if args.site:
        try:
            for name in sitelib.write_site(args.site):
                print(name)
        except OSError as exc:
            parser.error(str(exc))
        return 0
    if args.catalog:
        try:
            result = partslib.catalog_document(json.loads(args.catalog.read_text(encoding="utf-8")), theme=args.theme)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        _write_utf8_stdout(result)
        return 0
    if args.theme_wall is not None:
        try:
            sys.stdout.write(themelib.theme_wall_document(args.theme_wall))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        return 0
    if args.with_scripts is not None and not args.asset_base:
        parser.error("--with-scripts requires --asset-base")
    try:
        content = sys.stdin.read()
        css = (sourceslib.bundled_css() if args.css_bundle else "") + (args.css.read_text(encoding="utf-8") if args.css else "")
        if args.with_scripts is None:
            scripts: tuple[str, ...] = ()
        else:
            names = tuple(args.with_scripts) if args.with_scripts else ("ui.js",)
            scripts = shared_scripts(args.asset_base, names=names)
        result = pagelib.render_document(
            content,
            title=args.title,
            theme=args.theme,
            css=css,
            scripts=scripts,
            embedded_modules=("ui.js",) if args.embed_ui else (),
            module_mode=args.module_mode,
            trusted_html=content if args.trusted_html else None,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    sys.stdout.write(result)
    return 0


from pswlib import sources as sourceslib
from pswlib import components as componentslib
from pswlib import site as sitelib
from pswlib import btk_adapters as btkadapterlib

if __name__ == "__main__":
    raise SystemExit(main())


