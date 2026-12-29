"""Themes, layout presets and design presets, split out of pysaiyanweboo.py (#710).

``theme_palettes``, ``theme_css``, ``check_theme`` and ``theme_switch_html`` work with palettes; ``validate_layout_presets``
and ``validate_design_presets`` check presets; ``theme_wall`` draws the theme wall.
``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.theme``.
Helpers that still live in ``pysaiyanweboo`` are bound into this module's globals on the first call, so this module
can be imported while ``pysaiyanweboo`` is still loading.
"""
from __future__ import annotations

import colorsys
import functools
import random
import re
import sys
from collections.abc import Mapping, Sequence
from html import escape
from typing import Any

from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py

_ENTRY_NAMES = (
    "UI_FONT", "_CSS", "_PART_HEX6",
    "_luminance", "bundled_css", "contrast_ratio",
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
    from pswlib import components as componentslib  # 🧩 #710: components live in pswlib/components.py
    from pswlib import object_part_colors as objectpartslib  # 🎨 #710: object part colors live in pswlib/object_part_colors.py
    from pswlib import site as sitelib  # 🏠 #710: examples and the front page live in pswlib/site.py
    sources = {name: (sharedlib if hasattr(sharedlib, name) else sourceslib if hasattr(sourceslib, name) else partslib if hasattr(partslib, name) else componentslib if hasattr(componentslib, name) else objectpartslib if hasattr(objectpartslib, name) else sitelib if hasattr(sitelib, name) else entry) for name in _ENTRY_NAMES}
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
def random_theme(seed: int) -> dict[str, str]:
    """A seeded palette plus corner radius as ``--ui-*`` tokens; every text pair meets WCAG AA by construction."""
    rng = random.Random(seed)
    hue, dark, sat = rng.random(), rng.random() < 0.5, 0.15 + rng.random() * 0.35
    bg_l = 0.07 + rng.random() * 0.07 if dark else 0.92 + rng.random() * 0.06
    bg, panel = _hsl(hue, sat, bg_l), _hsl(hue, sat, min(1.0, bg_l + (0.05 if dark else 0.04)))
    grounds = (bg, panel)
    return {
        "--ui-bg": bg, "--ui-panel": panel,
        "--ui-fg": _readable(hue + (rng.random() - 0.5) * 0.1, 0.25, grounds, 7),
        "--ui-muted": _readable(hue, 0.12, grounds, 4.5),
        "--ui-border": _hsl(hue, 0.2, bg_l + (0.16 if dark else -0.16)),
        "--ui-accent": _readable(hue + 0.15 + rng.random() * 0.5, 0.55 + rng.random() * 0.3, grounds, 4.5),
        "--ui-danger": _readable(rng.random() * 0.03, 0.7, grounds, 4.5),
        "--ui-radius": ("0", ".25rem", ".5rem", "1rem")[int(rng.random() * 4)],
    }


@_from_entry
def theme_palette(hue: float, *, dark: bool = False, sat: float = 0.3, radius: str = ".5rem") -> dict[str, str]:
    """A palette for one hue (0..1): not random, and every text pair meets WCAG AA by construction.

    The same recipe as random_theme(), with the choices fixed: any hue gives a theme, so red, blue or any other color
    needs no hand-tuning. ``dark`` flips the grounds."""
    bg_l = 0.1 if dark else 0.95
    bg, panel = _hsl(hue, sat, bg_l), _hsl(hue, sat, min(1.0, bg_l + (0.05 if dark else 0.04)))
    grounds = (bg, panel)
    return {"--ui-bg": bg, "--ui-panel": panel, "--ui-fg": _readable(hue, 0.25, grounds, 7),
            "--ui-muted": _readable(hue, 0.12, grounds, 4.5), "--ui-border": _hsl(hue, 0.2, bg_l + (0.16 if dark else -0.16)),
            "--ui-accent": _readable(hue, 0.6, grounds, 4.5), "--ui-danger": _readable(0.0, 0.7, grounds, 4.5),
            "--ui-radius": radius}


@_from_entry
def theme_palettes() -> dict[str, dict[str, str]]:
    """The token-only themes by name. ``green`` is the one first built by hand in Ironmate's studio (measured against its
    palette), ``purple`` is flutter_navigation_basic's Material 3 baseline; red and blue are theme_palette(hue). Add a theme by adding
    its name to CANDIDATE_THEMES and a line here."""
    return {
        "green": {"--ui-bg": "#edf0ec", "--ui-panel": "#ffffff", "--ui-fg": "#163b3b", "--ui-muted": "#546a61",
                  "--ui-border": "#ccdcd4", "--ui-accent": "#126d66", "--ui-danger": "#a73528", "--ui-radius": ".5rem"},
        "red": theme_palette(0.0), "blue": theme_palette(0.6),
        # purple: flutter_navigation_basic's Material 3 baseline (seed #6750A4: surface, on-surface, outline variant, error),
        # kept here before that repository is archived.
        "purple": {"--ui-bg": "#fffbfe", "--ui-panel": "#f7f2fa", "--ui-fg": "#1c1b1f", "--ui-muted": "#49454f",
                   "--ui-border": "#cac4d0", "--ui-accent": "#6750a4", "--ui-danger": "#b3261e", "--ui-radius": ".5rem"},
        # terminal: MAKIMONO's terminal-lite (dark ASCII presentation, borders instead of shadows), returned here
        # so every repository can pick it. 🔤 Text keeps UI_FONT (Meiryo) under every theme; only code is mono.
        "terminal": {"--ui-bg": "#0a0e10", "--ui-panel": "#11171a", "--ui-fg": "#d5dee0", "--ui-muted": "#7c8a8d",
                     "--ui-border": "#2b3436", "--ui-accent": "#5fd7a7", "--ui-danger": "#ff8080", "--ui-radius": "0"},
    }


@_from_entry
def theme_css(name: str, tokens: dict[str, str]) -> str:
    """A consumer's own palette as one ``@layer theme`` block for ``body[data-ui-theme=NAME]`` — the same shape
    as the candidate themes in tokens.css, so ``render_document(theme=name, css=core_css() + theme_css(name, …))``
    gives a brand its colours without a stylesheet of its own. ``tokens`` are ``--ui-*`` custom properties
    (``--ui-bg`` is required: it decides ``color-scheme``). Calling it registers ``name`` for ``render_document``
    in this process (a page renderer calls it once, even if the bundle was written elsewhere)."""
    if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
        raise ValueError("theme name must be lowercase letters, digits and hyphens")
    if "--ui-bg" not in tokens or any(not key.startswith("--ui-") for key in tokens):
        raise ValueError("tokens are --ui-* custom properties and include --ui-bg")
    if not _PART_HEX6.fullmatch(tokens["--ui-bg"]):
        raise ValueError("--ui-bg must be #rrggbb (it decides color-scheme)")
    scheme = "dark" if _luminance(tokens["--ui-bg"]) < 0.18 else "light"
    declarations = ";".join(f"{k}:{v}" for k, v in tokens.items())
    REGISTERED_THEMES.add(name)  # render_document(theme=name) is now accepted in this process
    css = f'@layer theme{{body[data-ui-theme="{name}"]{{{declarations};color-scheme:{scheme}}}}}\n'
    _REGISTERED_THEME_CSS[name] = css
    return css


TEXT_TOKENS = ("--ui-fg", "--ui-muted", "--ui-accent", "--ui-danger")


@_from_entry
def check_theme(tokens: dict[str, str], *, minimum: float = 4.5, border_minimum: float = 1.2) -> list[str]:
    """Why a palette would not read (empty when it does): every text token (``TEXT_TOKENS``) must reach ``minimum``
    contrast (WCAG AA 4.5) on both grounds, ``--ui-bg`` and ``--ui-panel``; ``--ui-border`` must be visible against
    them (``border_minimum``); colours are ``#rrggbb``. Palettes from ``theme_palette()`` pass by construction; a
    hand-picked brand is checked here before ``theme_css`` / ``write_bundle`` ship it — run it in the consumer's tests."""
    problems = []
    for key in ("--ui-bg", "--ui-panel", *TEXT_TOKENS, "--ui-border"):
        if key not in tokens:
            problems.append(f"{key}: missing")
        elif not _PART_HEX6.fullmatch(tokens[key]):
            problems.append(f"{key}: {tokens[key]!r} is not #rrggbb")
    if problems:
        return problems
    grounds = {"--ui-bg": tokens["--ui-bg"], "--ui-panel": tokens["--ui-panel"]}
    for key in TEXT_TOKENS:
        for ground, colour in grounds.items():
            ratio = contrast_ratio(tokens[key], colour)
            if ratio < minimum:
                problems.append(f"{key} {tokens[key]} on {ground} {colour}: contrast {ratio:.2f} < {minimum}")
    for ground, colour in grounds.items():
        ratio = contrast_ratio(tokens["--ui-border"], colour)
        if ratio < border_minimum:
            problems.append(f"--ui-border {tokens['--ui-border']} on {ground} {colour}: contrast {ratio:.2f} < {border_minimum}")
    return problems


LAYOUT_PRESETS_SCHEMA = "pswb-layout-presets/1"


LAYOUT_CANDIDATES_SCHEMA = "pswb-layout-candidates/1"


_LAYOUT_ID = re.compile(r"[a-z][a-z0-9-]{0,31}")


_LAYOUT_VAR = re.compile(r"--ui-[a-z][a-z0-9-]{0,47}")


_LAYOUT_VALUE = re.compile(r"(?:0|\d{1,4}(?:\.\d{1,3})?(?:px|rem|em|%|vw|fr))")


MAX_LAYOUT_PRESETS = 12


@_from_entry
def validate_layout_presets(spec: Any) -> dict[str, Any]:
    """Checked ``pswb-layout-presets/1``: ``{"default", "presets": [{"id", "label", "vars", "note"?}]}``; every preset
    sets the same ``--ui-*`` variables and values are plain lengths only (the core reads ``--ui-text``, ``--ui-space``
    and ``--ui-max``; see ``EXAMPLES["page-layouts"]``)."""
    if not isinstance(spec, dict) or spec.get("schema") != LAYOUT_PRESETS_SCHEMA:
        raise ValueError(f"expected schema {LAYOUT_PRESETS_SCHEMA}")
    presets = spec.get("presets")
    if not isinstance(presets, list) or not 1 <= len(presets) <= MAX_LAYOUT_PRESETS:
        raise ValueError(f"presets must list 1..{MAX_LAYOUT_PRESETS} entries")
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    names = None
    for preset in presets:
        if not isinstance(preset, dict) or set(preset) - {"id", "label", "vars", "note"}:
            raise ValueError("a preset has id, label, vars and an optional note")
        pid, label, values = preset.get("id"), preset.get("label"), preset.get("vars")
        if not isinstance(pid, str) or not _LAYOUT_ID.fullmatch(pid) or pid in seen:
            raise ValueError(f"preset id must be a unique lowercase token: {pid!r}")
        if not isinstance(label, str) or not label.strip() or len(label) > 60:
            raise ValueError(f"preset {pid}: label must be 1..60 characters")
        if not isinstance(values, dict) or not values:
            raise ValueError(f"preset {pid}: vars must be a nonempty object")
        for name, value in values.items():
            if not _LAYOUT_VAR.fullmatch(name) or not isinstance(value, str) or not _LAYOUT_VALUE.fullmatch(value):
                raise ValueError(f"preset {pid}: {name}: {value!r} is not a --ui-* length")
        if names is not None and set(values) != names:
            raise ValueError(f"preset {pid}: every preset must set the same variables")
        names = set(values)
        note = preset.get("note", "")
        if not isinstance(note, str) or len(note) > 120:
            raise ValueError(f"preset {pid}: note must be at most 120 characters")
        seen.add(pid)
        out.append({"id": pid, "label": label, "vars": dict(values), "note": note})
    default = spec.get("default", out[0]["id"])
    if default not in seen:
        raise ValueError(f"default preset {default!r} is not listed")
    return {"default": default, "presets": out}


@_from_entry
def layout_presets_css(spec: Any) -> str:
    """CSS for switchable presets: the default on ``:root``, then one
    ``body:has(input[name=ui-layout][value=ID]:checked)`` rule per preset, so choosing a radio re-lays the page at
    once with no reload and no JavaScript, also from ``file://``. Put it after ``core_css()``; the switch itself is
    ``layout_switch_html(spec)``."""
    data = validate_layout_presets(spec)
    default = next(p for p in data["presets"] if p["id"] == data["default"])
    def decls(values: Mapping[str, str]) -> str:
        return ";".join(f"{name}:{value}" for name, value in values.items())
    rules = [":root{" + decls(default["vars"]) + "}"]
    rules += [f'body:has(input[name="ui-layout"][value="{p["id"]}"]:checked){{{decls(p["vars"])}}}' for p in data["presets"]]
    rules.append(".ui-layout-switch{display:flex;flex-wrap:wrap;gap:8px;border:1px solid var(--ui-border);"
                 "padding:8px;margin:16px 0}.ui-layout-switch label{display:inline-flex;gap:4px;align-items:center}"
                 ".ui-layout-switch small{color:var(--ui-muted)}")
    return "\n".join(rules) + "\n"


DESIGN_PRESETS_SCHEMA = "pswb-design-presets/1"


@_from_entry
def validate_design_presets(spec: Any, *, regions: Sequence[str], movable: Sequence[str], variables: Sequence[str]) -> dict[str, Any]:
    """A whole design preset: known region IDs in DOM reading order, label mode and checked layout lengths.
    The consumer supplies the closed region/variable sets and movable subset, never the manuscript."""
    if not isinstance(spec, dict) or spec.get("schema") != DESIGN_PRESETS_SCHEMA or set(spec) != {"schema", "scope", "default", "presets"}:
        raise ValueError(f"expected schema {DESIGN_PRESETS_SCHEMA}")
    scope = spec["scope"]
    if not isinstance(scope, str) or not _LAYOUT_ID.fullmatch(scope):
        raise ValueError("invalid design scope")
    if (not regions or len(set(regions)) != len(regions) or any(not isinstance(r, str) or not _LAYOUT_ID.fullmatch(r) for r in regions)
            or len(set(movable)) != len(movable) or not set(movable) < set(regions)):
        raise ValueError("invalid design region vocabulary")
    rows = spec["presets"]
    if not isinstance(rows, list) or not rows or not isinstance(spec["default"], str):
        raise ValueError("design presets and default must be listed")
    fixed = [r for r in regions if r not in movable]
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {"id", "label", "labels", "regions", "vars"}
                or row["labels"] not in ("iconic", "words") or not isinstance(row["regions"], list)
                or any(not isinstance(r, str) for r in row["regions"]) or sorted(row["regions"]) != sorted(regions)
                or [r for r in row["regions"] if r not in movable] != fixed
                or not isinstance(row["vars"], dict) or set(row["vars"]) != set(variables)):
            raise ValueError("invalid design preset")
    checked = validate_layout_presets({"schema": LAYOUT_PRESETS_SCHEMA, "default": spec["default"],
                                       "presets": [{k: row[k] for k in ("id", "label", "vars")} for row in rows]})
    return {"scope": scope, "regions": list(regions), "movable": list(movable), "default": checked["default"],
            "presets": [{**p, "labels": row["labels"], "regions": row["regions"]} for p, row in zip(checked["presets"], rows, strict=True)]}


@_from_entry
def design_presets_css(spec: Any, *, regions: Sequence[str], movable: Sequence[str], variables: Sequence[str]) -> str:
    """Scoped CSS from validated lengths only; other workshops and the global layout switch are unaffected."""
    data = validate_design_presets(spec, regions=regions, movable=movable, variables=variables)
    return "\n".join(f'[data-ui-design-scope="{data["scope"]}"][data-ui-design="{p["id"]}"]{{' +
                     ";".join(f"{key}:{value}" for key, value in p["vars"].items()) + "}" for p in data["presets"])


@_from_entry
def _attr_text(value: object) -> str:
    """🎮 Escape a Canvas widget value for a double-quoted HTML attribute (and safe text reuse)."""
    return escape(str(value), quote=True)


@_from_entry
def _attr_labels(words: Mapping) -> dict:
    """🎮 Escape every label in a Canvas widget's words mapping for attribute/text reuse."""
    return {key: _attr_text(value) for key, value in words.items()}


@_from_entry
def _part_words(words: Mapping[str, str] | None, defaults: Mapping[str, str], name: str) -> dict:
    """🎮 A Canvas part's words: its ``defaults`` with the host's own over them, each some text and none unknown."""
    if words is not None and (not isinstance(words, Mapping) or words.keys() - defaults.keys()
                              or not all(isinstance(v, str) and v.strip() for v in words.values())):
        raise ValueError(f"{name} words are {', '.join(defaults)}, each some text")
    return {**defaults, **(words or {})}


@_from_entry
def _design_regions(design: bool, *, controls: str = "movable") -> tuple[str, str, str, str, str]:
    """🎮 A Canvas part's optional host design: the workspace's opening and closing tags and the head, stage and
    controls region attributes (controls ``movable`` or ``live``); five empty strings when ``design`` is False."""
    if type(design) is not bool:
        raise ValueError("design must be a boolean")
    if not design:
        return "", "", "", "", ""
    return ('<div data-ui-design-workspace>', "</div>", ' data-ui-design-region="head" data-ui-design-live',
            ' data-ui-design-region="stage" data-ui-design-live', f' data-ui-design-region="controls" data-ui-design-{controls}')


@_from_entry
def _game_stage_css(eid: str, part: str, width: int, status: str) -> str:
    """🎮 The scoped CSS a Canvas replay opens with (tetris board, pyramid sort wave): the page's own colours around a black
    canvas. ``part`` prefixes its classes, ``width`` caps its stage and controls, ``status`` is its line the design sizes."""
    at = f"#{eid} .{part}-"
    return (
        f"#{eid}{{display:flex;flex-direction:column;align-items:center;gap:16px;font-family:{UI_FONT}}}"
        f"#{eid} *{{box-sizing:border-box}}"
        f"#{eid} [data-ui-design-workspace]{{display:contents}}"
        f"{at}head{{text-align:center}}{at}head:empty{{display:none}}"
        f"{at}title{{font-size:clamp(22px,4vw,30px);margin:0}}"
        f"{at}stage{{width:min(100%,{width}px);background:var(--ui-panel,#8881);"
        "border:1px solid var(--ui-border,#8888);border-radius:16px;padding:16px 14px 12px;"
        "text-align:center;font-variant-numeric:tabular-nums}"
        f"#{eid} canvas{{display:block;width:100%;height:auto;border-radius:10px;background:#06070c}}"
        f"{at}{status}{{margin:12px 0 4px;font-size:var(--ui-game-status-size,16px)}}"
        f"{at}controls{{width:min(100%,{width}px);display:flex;flex-wrap:wrap;"
        "gap:var(--ui-game-control-gap,8px);justify-content:center}"
        f"{at}controls>*{{min-height:44px;max-width:100%}}"
        f"{at}controls button{{padding:var(--ui-game-control-padding,8px) 12px}}"
        f"{at}speed{{display:flex;align-items:center;gap:8px;color:var(--ui-muted)}}"
    )


@_from_entry
def design_label_attrs(label: str) -> str:
    """One complete authored accessible label; strip only a leading non-alphanumeric symbolic token for words mode."""
    face, space, word = label.partition(" ")
    textual = word if space and word and any(ord(c) > 127 for c in face) and not any(c.isalnum() for c in face) else label
    return f' data-ui-design-iconic="{escape(label, quote=True)}" data-ui-design-words="{escape(textual, quote=True)}" aria-label="{escape(label, quote=True)}"'


@_from_entry
def _layout_note(preset: dict[str, Any], candidates: dict[str, Any] | None) -> str:
    if candidates is None:
        return preset["note"]
    row = candidates.get("presets", {}).get(preset["id"])
    if not row:
        return "not checked"
    passed, failed = row.get("passed", []), row.get("failed", [])
    parts = []
    if passed:
        parts.append("ok at " + ", ".join(f"{w}px" for w in passed))
    if failed:
        parts.append("check at " + ", ".join(f"{w}px" for w in failed))
    return "; ".join(parts)


@_from_entry
def layout_switch_html(spec: Any, candidates: dict[str, Any] | None = None, *, legend: str = "Layout") -> str:
    """Radio buttons, one per preset, the default checked; with a ``pswb-layout-candidates/1`` sweep result
    (BrowserTestKit btklib.layout_presets sweep) each is labelled with the widths where it held — none is disabled."""
    data = validate_layout_presets(spec)
    if candidates is not None and (not isinstance(candidates, dict) or candidates.get("schema") != LAYOUT_CANDIDATES_SCHEMA):
        raise ValueError(f"candidates must be {LAYOUT_CANDIDATES_SCHEMA}")
    items = []
    for p in data["presets"]:
        checked = " checked" if p["id"] == data["default"] else ""
        note = _layout_note(p, candidates)
        items.append(f'<label><input type="radio" name="ui-layout" value="{p["id"]}"{checked}> '
                     f'{escape(p["label"])}' + (f" <small>{escape(note)}</small>" if note else "") + "</label>")
    return f'<fieldset class="ui-layout-switch"><legend>{escape(legend)}</legend>' + "".join(items) + "</fieldset>"


@_from_entry
def auto_theme_tokens(theme: str = "auto") -> dict[str, dict[str, str]]:
    """🌗 The two palettes of a theme that follows the browser, by scheme. ``auto``: ``dark`` is the :root palette (modern),
    ``light`` the github-like token block. ``terminal``: its own dark palette, and a light one from ``theme_palette`` (paper,
    the same green). For something drawn once per scheme (a light and a dark SVG) that should match the pages."""
    if theme == "terminal":
        return {"light": theme_palette(0.42, sat=0.15, radius="0"), "dark": theme_palettes()["terminal"]}
    if theme != AUTO_THEME:
        raise ValueError(f"{theme!r} has one palette; auto and terminal follow the browser")
    def tokens(block: str) -> dict[str, str]:
        return {name: value.strip() for name, value in re.findall(r"(--ui-[\w-]+):([^;]+)", block)}
    root = re.match(r":root\{([^}]*)\}", _CSS["tokens.css"]).group(1)
    light = re.search(r'body\[data-ui-theme="github-like"\]\{([^}]*)\}', _CSS["themes/github-like.css"]).group(1)
    return {"light": tokens(light), "dark": tokens(root)}


@_from_entry
def _light_theme_css(theme: str, scheme: str = "") -> str:
    """The light half of a theme that follows the browser: ``auto_theme_tokens(theme)["light"]`` while it prefers light."""
    tokens = ";".join(f"{name}:{value}" for name, value in auto_theme_tokens(theme)["light"].items())
    return f'@media(prefers-color-scheme:light){{body[data-ui-theme="{theme}"]{{{tokens}{scheme}}}}}'


@_from_entry
def _auto_theme_css() -> str:
    """``data-ui-theme="auto"``: the dark :root palette (modern) unless the browser prefers light, then the
    github-like palette (the token block of themes/github-like.css, so the two never drift)."""
    return ('/* auto: dark, or the github-like palette when the browser prefers light. */\n'
            f'body[data-ui-theme="auto"]{{color-scheme:dark light}}{_light_theme_css(AUTO_THEME)}\n')


@_from_entry
def _token_theme_css() -> str:
    blocks = [_auto_theme_css() + "/* Candidate themes, token-only: palettes, no theme files (see theme_palettes()). */"]
    for name in CANDIDATE_THEMES:
        tokens = theme_palettes()[name]
        scheme = "dark" if _luminance(tokens["--ui-bg"]) < 0.18 else "light"
        blocks.append(f'body[data-ui-theme="{name}"]{{' + ";".join(f"{k}:{v}" for k, v in tokens.items()) + f";color-scheme:{scheme}}}")
    blocks.append(_light_theme_css("terminal", ";color-scheme:light"))   # 🖥️ terminal follows the browser, as auto does
    # One @layer theme block, like themes/*.css and theme_css(): unlayered token rules would always
    # beat a consumer's layered theme, whichever source came first (#687).
    return "@layer theme{\n" + "\n".join(blocks) + "\n}\n"


@_from_entry
def _hsl(hue: float, sat: float, light: float) -> str:
    r, g, b = colorsys.hls_to_rgb(hue % 1.0, min(max(light, 0.0), 1.0), min(max(sat, 0.0), 1.0))
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


@_from_entry
def _readable(hue: float, sat: float, grounds: tuple[str, ...], minimum: float) -> str:
    """Start at mid lightness and move away from the grounds until the color reads on all of them."""
    step = -0.02 if sum(_luminance(g) for g in grounds) / len(grounds) > 0.18 else 0.02
    light = 0.5
    for _ in range(50):
        color = _hsl(hue, sat, light)
        if all(contrast_ratio(color, g) >= minimum for g in grounds):
            return color
        light += step
    return "#000000" if step < 0 else "#ffffff"


@_from_entry
def theme_wall(seeds: Any) -> str:
    """One block of cells, each under its own random theme (inline ``--ui-*`` tokens): themes side by side for review."""
    cells = []
    for seed in seeds:
        theme = random_theme(int(seed))
        style = ";".join(f"{name}:{value}" for name, value in theme.items())
        cells.append(
            f'<section class="ui-wall-cell" data-seed="{int(seed)}" style="{style}"><h3>seed {int(seed)}</h3>'
            '<p class="ui-muted">Muted text on the panel.</p><span class="ui-tag">tag</span> '
            '<button class="ui-button" type="button">Button</button> <a href="#" style="color:var(--ui-accent)">Accent</a> '
            '<span style="color:var(--ui-danger)">Danger</span><div class="ui-card">Card</div></section>')
    return f'<div class="ui-wall">{"".join(cells)}</div>'


@_from_entry
def theme_wall_document(count: int) -> str:
    if type(count) is not int or count < 0:
        raise ValueError("theme wall count must be a nonnegative integer")
    return pagelib.render_document(trusted_html=theme_wall(range(count)), title="Theme wall", css=bundled_css() + _WALL_CSS)


@_from_entry
def seed_roll_html(css: str = "") -> str:
    """The 🎲 button ``bindSeed()`` binds: one tap puts a random seed's palette on the page."""
    klass = f' class="{escape(css, quote=True)}"' if css else ""
    return f'<button{klass} type="button" data-ui-seed-roll aria-label="Random seed" title="Random seed">🎲</button>'


@_from_entry
def labels_switch_html(*, face: str = "💻", word: str = "📱 To iconic", label: str = "💻 To textual ↔️ 📱 To iconic", id: str = "") -> str:
    """💻 ⇄ 📱 one button ``bindLabels()`` binds: it flips ``<body data-ui-labels>`` between ``emoji`` (the default, the face
    shown) and ``words`` (every ``data-ui-word`` element shows its short word, as on a PC). ``word`` is what the button itself
    says while words show, so it reads as the way back. A header row with ``key: "labels"`` does the same; see ``chrome_html``.

    Mark a control for it with ``data-ui-word="短い言葉"`` beside its emoji face, and a row of controls with
    ``data-ui-group="create"`` (any name): the groups after the first get a light dashed line above them. ``id`` lets a host whose
    header carries the same switch (a ``labels`` row) hide this one."""
    ident = f' id="{escape(id)}"' if id else ""
    return (f'<button type="button" class="ui-button"{ident} data-ui-labels-switch data-ui-word="{escape(word)}" '
            f'aria-pressed="false" aria-label="{escape(label)}" title="{escape(label)}">{escape(face)}</button>')


@_from_entry
def theme_switch_html(*, legend: str = "Theme", control: str = "radio", page_option: str | None = None) -> str:
    """The named themes as radios (``bindTheme()`` binds them): modern is checked; the others are THEMES and CANDIDATE_THEMES.

    ``control="select"`` gives one labeled dropdown instead (a header has no room for seven radios). ``page_option`` is the
    label of an extra first choice, "the page's own theme": the palettes then recolour a page only when a visitor picks
    one, and a page whose own look changes (display modes) reports it with ``pageTheme()`` from ui.js."""
    if control not in ("radio", "select"):
        raise ValueError("control must be 'radio' or 'select'")
    themes = (*THEMES, *CANDIDATE_THEMES)
    if control == "select":
        marks = {name: ("⬛" if _luminance(tokens["--ui-bg"]) < 0.18 else "⬜") for name, tokens in theme_palettes().items()} | {"terminal": "🌗"}
        own = f'<option value="">{escape(page_option)}</option>' if page_option is not None else ""
        return (f'<label class="ui-layout-switch">{escape(legend)} <select data-ui-theme-switch>{own}'
                + "".join(f'<option value="{t}"{" selected" if t == "modern" and page_option is None else ""}>'
                          f'{marks.get(t, "🎨")} {t}</option>' for t in themes) + "</select></label>")
    if page_option is not None:
        raise ValueError("page_option needs control='select'")
    return (f'<fieldset class="ui-layout-switch"><legend>{escape(legend)}</legend>'
            + "".join(f'<label><input type="radio" name="ui-theme" value="{t}"{" checked" if t == "modern" else ""}> {t}</label>'
                      for t in themes) + "</fieldset>")


# 🎨 #710: theme names, registered palettes and core_css, moved from pysaiyanweboo.py
THEMES = ("modern", "github-like")

# Token-only candidates: their values live in the Python tokens.css source; not in contract v1 yet.
CANDIDATE_THEMES = ("green", "red", "blue", "purple", "terminal")

AUTO_THEME = "auto"  # the :root (modern) palette, or github-like when the browser prefers light; tokens.css carries it

REGISTERED_THEMES: set[str] = set()  # consumers' palettes, registered by theme_css() in this process

_REGISTERED_THEME_CSS: dict[str, str] = {}  # their CSS, so page_document can embed a brand it was told about

def _theme_name(theme: Any) -> bool:
    """A theme the page may name: one of ours, ``auto``, or a consumer's own registered with ``theme_css``."""
    return isinstance(theme, str) and (theme in THEMES or theme in CANDIDATE_THEMES or theme == AUTO_THEME
                                       or theme in REGISTERED_THEMES)

def core_css(theme: str = "modern") -> str:
    from pswlib import sources as sourceslib  # 📦 #710: stylesheets live in pswlib/sources.py

    """The small bundle for a consumer's report page: tokens, base, components and one theme (about 4 KB),
    against ``bundled_css()``'s every stylesheet (tens of KB). ``theme`` is a ``themes/<name>.css`` source or a
    ``CANDIDATE_THEMES`` palette (those live in tokens.css already); ``render_document(theme=...)`` must name
    the same theme for it to apply."""
    source = f"themes/{theme}.css"
    if source not in sourceslib._CSS and theme not in CANDIDATE_THEMES and theme != AUTO_THEME:
        raise ValueError(f"unknown theme: {theme!r}")
    order = [*sourceslib._CSS_CORE, *([source] if source in sourceslib._CSS else [])]
    parts = ["@layer base,components,theme;\n"]
    for name in order:
        parts.append(f"/* css/{name} */\n{sourceslib.css_source(name).replace(chr(13) + chr(10), chr(10)).strip(chr(10))}\n")
    return "".join(parts)

# Relative media time is independent of the UTC appointment timeline.

























































































































































































































































PARTS_THEMES = (*THEMES, *CANDIDATE_THEMES, AUTO_THEME)

_WALL_CSS = (
    ".ui-wall{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px}"
    ".ui-wall-cell{border:1px solid var(--ui-border);padding:16px;border-radius:var(--ui-radius);background:var(--ui-bg);color:var(--ui-fg)}"
    ".ui-wall-cell h3{margin:0 0 8px}"
)

def output_palettes() -> dict[str, dict[str, str]]:
    """🖥️ The grounds an ``output`` block's ``theme`` names, as ``--ui-*`` tokens: the two of ``auto_theme_tokens()`` and three
    coloured dark ones from ``theme_palette`` (every text pair meets WCAG AA). ``auto`` is none of them: the page's own tokens."""
    grounds = {name: theme_palette(hue, dark=True, sat=0.6) for name, hue in (("green", 0.33), ("amber", 0.11), ("blue", 0.6))}
    return {**{scheme: auto_theme_tokens()[scheme] for scheme in ("dark", "light")}, **grounds}
