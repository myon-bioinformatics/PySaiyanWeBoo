"""Guide sites: the home screen, a guide built from page specs, overlays and feature pages, split out of pysaiyanweboo.py (#710).

``guide_site`` writes a whole guide under a directory, ``home_screen`` makes its icons and manifest, and
``add_features`` puts feature pages beside it. ``pysaiyanweboo`` does not re-export these names: callers import them
from ``pswlib.guide``. Helpers that still live in ``pysaiyanweboo`` are bound into this module's globals on the first
call, so this module can be imported while ``pysaiyanweboo`` is still loading.
"""
from __future__ import annotations

import ast
import base64
import functools
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request
from html import escape, unescape
from pathlib import Path
from typing import Any, Sequence
from urllib.parse import quote

from pswlib import page as pagelib
from pswlib.assets import asset_text

_ENTRY_NAMES = (
    "COMPONENTS", "_PAGE_WORDS", "_RUNBOOK_IMPORTS", "_spec_href", "_spec_text", "js_source", "run_steps",
)
_bound = False


def _bind_entry() -> None:
    """Copy the helpers that still live in ``pysaiyanweboo`` into this module's globals, once it has finished loading."""
    global _bound
    if _bound:
        return
    entry = sys.modules.get("pysaiyanweboo")
    if entry is None or not hasattr(entry, "platform_name"):
        import pysaiyanweboo as entry  # noqa: F811
    from pswlib import runbook as runbooklib  # 🤖 #710: runbooks live in pswlib/runbook.py
    from pswlib import shared as sharedlib  # #710: shared helpers live in pswlib/shared.py
    from pswlib import sources as sourceslib  # #710: browser modules and stylesheets live in pswlib/sources.py
    from pswlib import parts as partslib  # #710: page parts live in pswlib/parts.py
    from pswlib import components as componentslib  # 🧩 #710: components live in pswlib/components.py
    from pswlib import object_part_colors as objectpartslib  # 🎨 #710: object part colors live in pswlib/object_part_colors.py
    from pswlib import site as sitelib  # 🏠 #710: examples and the front page live in pswlib/site.py
    sources = {name: (runbooklib if hasattr(runbooklib, name) else sharedlib if hasattr(sharedlib, name) else sourceslib if hasattr(sourceslib, name) else partslib if hasattr(partslib, name) else componentslib if hasattr(componentslib, name) else objectpartslib if hasattr(objectpartslib, name) else sitelib if hasattr(sitelib, name) else entry) for name in _ENTRY_NAMES}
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


# 🏠 Home screen: what "Add to Home Screen" (iOS: apple-touch-icon 180) and Android / desktop shortcuts (manifest 192 · 512)
# need, made from the page's own icon. Square and opaque, scaled by nearest neighbour without Pillow (pixel icons stay crisp).
HOME_SIZES = (180, 192, 512)


HOME_MANIFEST = "manifest.webmanifest"


@_from_entry
def _home_spec(home: Any) -> dict[str, Any]:
    if not isinstance(home, dict) or home.keys() - {"short_name", "source_sha256", "icons"}:
        raise ValueError("home has short_name, source_sha256 and icons")
    short = _spec_text(home.get("short_name"), "home short_name", limit=32, required=True)
    icons = home.get("icons")
    if not isinstance(icons, dict) or set(icons) != {str(s) for s in HOME_SIZES} or not all(isinstance(v, str) for v in icons.values()):
        raise ValueError(f"home icons are Base64 PNGs keyed {', '.join(map(str, HOME_SIZES))}")
    return {"short_name": short, "source_sha256": str(home.get("source_sha256", "")), "icons": icons}


@_from_entry
def home_screen_icon(png: bytes, size: int) -> bytes:
    """One square, opaque ``size`` px PNG from an 8-bit PNG: padded to a square and its transparency flattened onto its
    top-left colour (white if that is see-through — iOS would paint it black), scaled by nearest neighbour."""
    from pswlib.studio import studio_png_decode   # 🖌️ #717: the studio lives in pswlib/studio.py
    from pswlib.cacherecycle import resize_pixels

    return resize_pixels(*studio_png_decode(png), size, opaque=True, nearest=True)


@_from_entry
def home_screen(spec: Any, root: Path | str) -> tuple[dict[str, Any], dict[str, bytes]]:
    """🏠 For a ``pswb-page/1`` spec whose ``icon`` is a local PNG under ``root``: the spec with ``home`` filled in
    (short name, the source's SHA-256 and each size as Base64 — a cache Python can read back without decoding again;
    kept when the source is unchanged) and the files to write next to the page: ``icon-180/192/512.png`` and the manifest.
    An ``icon-<size>.png`` already under ``root`` (e.g. made by CaChereCyCle's ``sync``, which averages when shrinking)
    is used as it is; only missing sizes are made here. The short name is ``home.short_name`` when given, else the
    title without " 利用ガイド"."""
    if not isinstance(spec, dict) or not isinstance(spec.get("icon"), str):
        raise ValueError("home_screen needs a page spec with an icon")
    source = (Path(root) / _spec_href(spec["icon"])).read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    title = _spec_text(spec.get("title"), "title", limit=200, required=True)
    given = spec.get("home") if isinstance(spec.get("home"), dict) else {}
    short = given.get("short_name") or title.replace(" 利用ガイド", "").strip()[:32]
    cached = given.get("icons") if given.get("source_sha256") == digest else None
    cached = cached if isinstance(cached, dict) and set(cached) == {str(s) for s in HOME_SIZES} else {}
    icons = {}
    for s in HOME_SIZES:
        made = Path(root) / f"icon-{s}.png"
        icons[str(s)] = (base64.b64encode(made.read_bytes()).decode("ascii") if made.is_file() else
                         cached.get(str(s)) or base64.b64encode(home_screen_icon(source, s)).decode("ascii"))
    home = _home_spec({"short_name": short, "source_sha256": digest, "icons": icons})
    manifest = {"name": title, "short_name": home["short_name"], "start_url": "./", "scope": "./", "display": "browser",
                "icons": [{"src": f"icon-{s}.png", "sizes": f"{s}x{s}", "type": "image/png", "purpose": "any"} for s in HOME_SIZES]}
    files = {f"icon-{s}.png": base64.b64decode(icons[str(s)]) for s in HOME_SIZES}
    files[HOME_MANIFEST] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    return {**spec, "home": home}, files


_FEATURES_SHIM = asset_text("features-shim.js")


@_from_entry
def _features_api(source: str, *, namespaces: bool = False) -> tuple[str, list[list[str]]]:
    tree = ast.parse(source)
    defs: dict[str, tuple[str, str]] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            kind = "🧱" if isinstance(node, ast.ClassDef) else "🔧"
            defs[node.name] = (kind, (ast.get_docstring(node) or "").strip().split("\n", 1)[0])
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(target, ast.Name):
                    defs.setdefault(target.id, ("📦", ""))
    names: list[str] | None = None
    for node in tree.body:
        value = node.value if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)) else None
        target = (node.targets[0] if isinstance(node, ast.Assign) else getattr(node, "target", None)) if value is not None else None
        if isinstance(target, ast.Name) and target.id == "__all__" and isinstance(value, (ast.List, ast.Tuple)):
            listed = [e.value for e in value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            names = (names or []) + listed if isinstance(node, ast.AugAssign) else listed
    if names is None:
        label = "feat-public"
        names = [n for n, (kind, _) in defs.items() if not n.startswith("_") and kind != "📦"]
    else:
        label = "feat-all"
    rows = []
    for name in dict.fromkeys(names):
        kind, doc = defs.get(name, ("↪️", ""))
        rows.append([f"{kind} {name}" + ("()" if kind == "🔧" else ""), doc])
    if namespaces:
        exported = set(names) if label == "__all__" else None
        for node in tree.body:
            if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Call):
                continue
            if not isinstance(node.value.func, ast.Name) or node.value.func.id != "SimpleNamespace":
                continue
            for target in node.targets:
                if not isinstance(target, ast.Name) or target.id.startswith("_"):
                    continue
                if exported is not None and target.id not in exported:
                    continue
                if exported is None:
                    rows.append([f"📦 {target.id}", ""])
                for keyword in node.value.keywords:
                    if keyword.arg and not keyword.arg.startswith("_"):
                        value = keyword.value
                        kind, doc = defs.get(value.id, ("↪️", "")) if isinstance(value, ast.Name) else ("📦", "")
                        name = f"{target.id}.{keyword.arg}" + ("()" if kind == "🔧" else "")
                        rows.append([f"{kind} {name}", doc])
    return label, rows


@_from_entry
def feature_modules(name: str, root: Any = ".") -> list[Path]:
    """🔍 The Python file a repository's 機能全一覧 reads when none is named: ``<name>.py`` (lower case, - as _), else the initials
    (search_seq_including_spaces → ssis.py, CaChereCyCle → cccc.py), the first that is there under ``root``; none: ``[]``."""
    words = re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", name)
    for guess in (name.lower().replace("-", "_") + ".py", "".join(w[0] for w in words).lower() + ".py"):
        if (Path(root) / guess).is_file():
            return [Path(root) / guess]
    return []


_GUIDE_INPUT = re.compile(r"^\s+(guide_page|guide_assets|guide_brand|guide_features|guide_features_config|guide_dir|guide_hosted_modules):[ \t]*(.*?)[ \t]*(?:#.*)?$", re.M)


@_from_entry
def guide_inputs(root: Any = ".") -> dict[str, Any]:
    """📘 What a repository tells the Pages workflow about its guide: the ``guide_*`` inputs of the job in ``.github/workflows/``
    that calls ``reusable-pages-static.yml`` — ``page``, ``assets`` (``SRC=DEST`` pairs), ``features`` (a list; ``["-"]``: none),
    ``features_config``, ``dir``, ``hosted_modules`` and ``brand`` (a CaChereCyCle id) — so a laptop builds the guide from the same words CI does (``guide_site(**guide_inputs())``).
    ``{}`` when no workflow builds one."""
    for path in sorted((Path(root) / ".github" / "workflows").glob("*.y*ml")):
        text = path.read_text(encoding="utf-8")
        if "reusable-pages-static.yml" not in text:
            continue
        found, lines = {}, text.splitlines()
        for at, line in enumerate(lines):
            m = _GUIDE_INPUT.match(line)
            if not m:
                continue
            value = m[2]
            if value in (">", ">-", "|", "|-"):                         # a block scalar: the more-indented lines below it
                indent, value = len(line) - len(line.lstrip()), []
                for more in lines[at + 1:]:
                    if more.strip() and len(more) - len(more.lstrip()) <= indent:
                        break
                    value.append(more.split("#", 1)[0].strip() if more.lstrip().startswith("#") else more.strip())
                value = " ".join(v for v in value if v)
            found[m[1][6:]] = value.strip("'\"")
        if "page" not in found:
            continue
        return {"page": Path(root) / found["page"], **({"assets": found["assets"].split()} if found.get("assets") else {}),
                **({"features": found["features"].split()} if found.get("features") else {}),
                **({"features_config": Path(root) / found["features_config"]} if found.get("features_config") else {}),
                **({"hosted_modules": True} if found.get("hosted_modules") == "true" else {}),
                **({"dir": found["dir"]} if found.get("dir") else {}), **({"brand": found["brand"]} if found.get("brand") else {})}
    return {}


@_from_entry
def _spec_file(path: Any) -> Any:
    """📜 A page or features-config file: ``*.toon`` through Ironmate's pinned TOON reader, any other name as JSON (unchanged)."""
    text = Path(path).read_text(encoding="utf-8")
    if Path(path).suffix != ".toon":
        return json.loads(text)
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib.json_structure import parse_toon
    return parse_toon(text)


@_from_entry
def _copy_guide_assets(assets: Any, root: Path, site: Path) -> None:
    for pair in assets or []:
        source, _, target = str(pair).partition("=")
        if not target:
            raise ValueError(f"an asset is SRC=DEST: {pair}")
        (site / target).parent.mkdir(parents=True, exist_ok=True)
        if (root / source).is_dir():
            shutil.copytree(root / source, site / target, dirs_exist_ok=True)
        else:
            shutil.copy2(root / source, site / target)


@_from_entry
def _normalize_guide_tabs(spec: dict[str, Any], *, root: Path, site: Path, repository: str | None) -> None:
    guide = next((b for b in spec["blocks"] if b.get("type") == "tabs" and b.get("id") == "guide"), None)
    if not guide:
        return
    tabs = guide["tabs"]
    # The published spec, tab and overlay model must agree. Keep instructions-only tabs as guides.
    for tab in tabs:
        if tab["label"] == _PAGE_WORDS["guide-verify"][0] and any(
            step.get("ran") is not None for block in tab["blocks"] if block.get("type") == "runbook"
            for book in block.get("books", []) for step in book.get("runbook", {}).get("steps", [])
        ):
            tab["label"] = _PAGE_WORDS["guide-results"][0]
    labels = {tab["label"] for tab in tabs}
    workflow = Path(root) / ".github/workflows/ci.yml"
    if repository and workflow.is_file() and len(tabs) < pagelib._TABS_MAX and labels.isdisjoint(
            {_PAGE_WORDS["guide-verify"][0], _PAGE_WORDS["guide-results"][0]}):
        tabs.append({"label": _PAGE_WORDS["guide-verify"][0], "blocks": [{"type": "links", "items": [
            {"label": "CI の検証結果", "href": f"https://github.com/{repository}/actions/workflows/ci.yml"}]}]})
    # 🎞 every guide has the tab: the GIF when there is one, else PSWB's words that wait for it (a spec that still carries
    # those words gets the GIF in their place; a tab of the repository's own words stays as written)
    demo = next((tab for tab in tabs if tab["label"] == "🎞 GIF デモ"), None)
    wait = [{"type": "text", "text": "🎞 まだ GIF はありません。ブラウザテストや実行の様子を GIF にしたら、ここに並びます。", "muted": True}]
    shown = [{"type": "image", "src": "./demos/browser.gif", "alt": "ブラウザの操作例"}] if (site / "demos/browser.gif").is_file() else wait
    if demo is None and len(tabs) < pagelib._TABS_MAX:
        tabs.append({"label": "🎞 GIF デモ", "blocks": shown})
    elif demo is not None and [{**b, "muted": True} for b in demo["blocks"]] == wait:      # muted or not, as the specs wrote them
        demo["blocks"] = shown
    tabs.sort(key=_guide_rank)
    if _guide_rank(tabs[0]) == 0:                                   # 🧩 opens with 📥 取得 · ▶️ 実行, the repository's own after
        tabs[0]["blocks"].sort(key=_guide_rank)


@_from_entry
def guide_site(page: Any, site: Any, *, repository: str | None = None, features: Any = None, features_config: Any = None,
               root: Any = ".", layouts: Any = None, log: Any = None, assets: Any = None, dir: str = "", brand: str | None = None,
               cacherecycle: Any = None, hosted_modules: bool = False, overlay: Path | str | None = None,
               overlay_root: Path | str | None = None, model_output: Path | str | None = None) -> list[Path]:
    """📘 A repository's guide, the one the Pages workflow publishes, in one call (CLI: ``--page page.json --site DIR``): the page
    (``index.html``) and its effective spec (``guide.page.json``) under ``site``, everything decided as CI decides it, so it builds
    the same on a laptop. The published spec includes generated features, tabs and runbook results even without an icon;
    ``guide_model`` can read it for a later overlay without rebuilding or rerunning commands. The source spec is left unchanged.

    🧩 the 機能全一覧 reads ``features`` (Python files; ``["-"]``: none), the sources and invocations of ``features_config``, or, when
    neither is given, the repository's own module (``feature_modules``); 🤖 runbook steps marked ``run: true`` run in ``root`` first;
    📲 a spec with an ``icon`` gets icon-180/192/512.png, the manifest and its Base64 cache (``home_screen``); ``repository`` puts
    the way back first (🏠 the owner's portfolio · 🐙 the repository). ``assets`` (``SRC=DEST`` pairs, SRC under ``root``) are copied
    in first, a folder whole, as the workflow's ``guide_assets``; the guide's tabs come in one order (``_guide_rank``) with 🔬 a link to
    CI when it has ``ci.yml`` and 🎞 always — ``demos/browser.gif`` when it is there, else words that wait for it; ``dir`` puts the guide
    one folder down (``guide_dir``);
    ♻️ ``brand`` (``guide_brand``) writes icon.png, favicon.png and icon-180/192/512.png from CaChereCyCle's store as the workflow
    does, with ``cacherecycle`` (its ``cacherecycle.py``), else the one in ``root``, ``root/.cacherecycle`` or a ``CaChereCyCle``
    checkout beside ``root``, else a shallow clone of it. With ``hosted_modules``, publish the runbook and used component modules under
    ``vendor/pswb/js/`` next to the guide and import them from there. 🧪 ``overlay`` (a folder, not the site's) lays the guide's 型
    (``guide_model``) over the page just built (``page_overlay``) and writes ``overlay-<width>.png`` and ``overlay.md`` (a line
    ``- …`` each place they do not lie on each other, or ⚠️ why they could not be laid) there. BrowserTestKit serves the public tree
    from ``overlay_root`` (default: ``site`` before ``dir`` is appended), including the guide's relative assets. ``model_output``
    saves that same model HTML outside the site without opening a browser, after features, runbook results and generated tabs
    are known. Later builders can finish the site before ``guide_overlay`` compares it, without building the guide twice.
    Returns the files written."""
    page, root = Path(page), Path(root)
    overlay_root = Path(overlay_root) if overlay_root is not None else Path(site)
    site = Path(site) / dir if dir else Path(site)
    if dir and (dir.startswith("/") or ".." in Path(dir).parts):
        raise ValueError("dir is a folder inside the site")
    if model_output is not None and not site.resolve().is_relative_to(overlay_root.resolve()):
        raise ValueError("site must be inside overlay_root when saving a model")
    if model_output is not None and Path(model_output).resolve().is_relative_to(overlay_root.resolve()):
        raise ValueError("model_output must be outside the public site")
    _copy_guide_assets(assets, root, site)
    if brand:
        _brand_icons(brand, site, cacherecycle, root, log)
    spec = _spec_file(page)
    if features and features_config:
        raise ValueError("give features or features_config, not both")
    if features_config:
        spec = _put_features(spec, _feature_config_sections(_spec_file(features_config)),
                             source_key=Path(features_config).name)     # 🧩 the hand-written sections stay beside the full lists
    else:
        modules = [Path(m) for m in features or []]
        if not modules:
            modules = feature_modules((repository or root.resolve().name).rpartition("/")[2], root)
        for module in modules if modules != [Path("-")] else []:
            spec = add_features(spec, module)
    if '"run": true' in json.dumps(spec):
        spec = run_steps(spec, cwd=root, log=log)
    _normalize_guide_tabs(spec, root=root, site=site, repository=repository)
    site.mkdir(parents=True, exist_ok=True)
    _size_images(spec["blocks"], site)                                  # 📐 each local GIF/PNG keeps its box while it loads (#687)
    files = {}
    icon = spec.get("icon")
    if isinstance(icon, str) and not (site / _spec_href(icon)).is_file():   # 📲 a laptop without the brand's icon builds the rest
        if log:
            print(f"📲 {icon} is not under {site}: no home-screen icons", file=log)
    elif isinstance(icon, str):
        spec, files = home_screen(spec, site)
    files["guide.page.json"] = (json.dumps(spec, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    module_base = "./vendor/pswb" if hosted_modules else None
    built = pagelib.page_document(spec, layouts=layouts, module_base=module_base)
    if module_base is not None:
        js_dir = f"{module_base}/js"
        (site / js_dir).mkdir(parents=True, exist_ok=True)
        imports = dict(_RUNBOOK_IMPORTS)
        if " data-ui-file-capacity>" in built:
            imports.update(COMPONENTS["file-capacity"]["imports"])
        files.update((f"{js_dir}/{name}", js_source(name).encode("utf-8")) for name in imports)
    files["index.html"] = (pagelib.add_back_nav(built, repository, chrome=True, doors=repository_oss(root, repository))
                           if repository else built).encode("utf-8")
    for name, data in files.items():
        (site / name).write_bytes(data)
    written = [site / name for name in files]
    if model_output is not None or overlay is not None:
        model = guide_model(spec, repository, module_base=module_base)
        if model_output is not None:
            target = Path(model_output)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(model, encoding="utf-8")
            written.append(target)
        if overlay is not None:
            guide_overlay(model, site / "index.html", site_root=overlay_root, output_dir=overlay, title=spec["title"])
            written += sorted(Path(overlay).glob("overlay-*.png")) + [Path(overlay) / "overlay.md"]
    return written


@_from_entry
def _size_images(blocks: Any, site: Path) -> None:
    """📐 Each ``image`` block of a spec (in tabs, cards, sections, details, accordions and galleries too) whose GIF or PNG is a file under ``site`` and that
    says neither ``width`` nor ``height`` gets both from the file's header, so the page keeps its place while the image loads."""
    for block in blocks if isinstance(blocks, list) else []:
        if not isinstance(block, dict):
            continue
        for inner in [block.get("blocks"), *(held.get("blocks") for key in ("tabs", "items") for held in block.get(key) or [] if isinstance(held, dict))]:
            _size_images(inner, site)
        src = block.get("src")
        if block.get("type") != "image" or "width" in block or "height" in block or not isinstance(src, str) or "://" in src:
            continue
        try:
            with open(site / src.partition("#")[0].partition("?")[0], "rb") as file:
                head = file.read(24)
        except OSError:
            continue
        box = (struct.unpack("<HH", head[6:10]) if head[:6] in (b"GIF87a", b"GIF89a") and len(head) >= 10 else
               struct.unpack(">II", head[16:24]) if head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR" and len(head) == 24 else None)
        if box and all(1 <= n <= 8192 for n in box):
            block["width"], block["height"] = box


@_from_entry
def repository_oss(root: Any = ".", repository: str | None = None) -> list[dict[str, str]]:
    """📜 The OSS a repository's checkout says it uses, as the side's 🚪 rows (``{label, href}``: ``📜 name`` and where the OSS is
    developed): each repository ``vendor.lock.json`` (``vendor-lock/1``) pins (``repository`` itself left out), then the direct npm
    packages ``package-lock.json`` locks, at the source their ``package.json`` names (``node_modules``' copy, else the npm registry's
    for the locked version): its ``repository`` on GitHub, GitLab, Bitbucket or any git host, else its ``homepage``. A package that
    names neither is left out rather than guessed. One row per source, 32 at most; none without those files. The guide's 🚪
    (``guide_site``) lists them, so a lock that changes changes the guide on its next build."""
    root, rows = Path(root), {}
    hosts = {"github": "github.com", "gitlab": "gitlab.com", "bitbucket": "bitbucket.org"}

    def read(name):
        try:
            return json.loads((root / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def source(name, version):                                          # 🐙 (label, page) where the package says it is developed
        said = read(f"node_modules/{name}/package.json")
        if not (said.get("repository") or said.get("homepage")):
            try:
                request = urllib.request.Request(f"https://registry.npmjs.org/{name.replace('/', '%2F')}/{version}",
                                                 headers={"User-Agent": "PySaiyanWeBoo/1.0 (guide OSS)"})
                with urllib.request.urlopen(request, timeout=5) as response:
                    said = json.loads(response.read(1 << 20))
            except (OSError, ValueError):
                said = {}
        place = said.get("repository")
        place = str(place.get("url", "") if isinstance(place, dict) else place or "").strip()
        found = (re.fullmatch(r"(?:(github|gitlab|bitbucket):)?([\w.-]+/[\w.-]+?)(?:\.git)?", place)
                 or re.fullmatch(r"(?:git\+)?(?:https?|git|ssh)://(?:[^@/]+@)?([\w.-]+)(?::\d+)?/([^#?]+?)(?:\.git)?/?(?:[#?].*)?", place)
                 or re.fullmatch(r"(?:[\w.-]+@)?([\w.-]+):([^#?/][^#?]*?)(?:\.git)?", place))
        if found:
            host, path = hosts.get(found[1] or "github", found[1]), found[2]
            return path.rstrip("/").rpartition("/")[2], f"https://{host}/{path.rstrip('/')}"
        homepage = said.get("homepage")
        if isinstance(homepage, str) and homepage.startswith(("https://", "http://")):
            return name, homepage.partition("#")[0].rstrip("/")
        return None

    def row(name, href):
        rows.setdefault(href, {"label": f"📜 {name}"[:40], "href": href})

    for owner in dict.fromkeys(entry["repository"] for entry in read("vendor.lock.json").get("files", [])
                               if isinstance(entry, dict) and entry.get("repository") and entry["repository"] != repository):
        row(owner.rpartition("/")[2], f"https://github.com/{owner}")
    packages = read("package-lock.json").get("packages", {})
    top = packages.get("", {}) if isinstance(packages, dict) else {}
    for name in sorted({**top.get("dependencies", {}), **top.get("devDependencies", {})}):
        version = packages.get(f"node_modules/{name}", {}).get("version")
        found = version and source(name, version)
        if found:
            row(*found)
    return list(rows.values())[:32]


@_from_entry
def guide_overlay(model: str, actual: Path, *, output_dir: Path | str, site_root: Path | str | None = None,
                  title: str | None = None) -> list[str]:
    """🧪 Compare an already built guide with a saved model, without regenerating HTML, assets or runbook results.
    ``page_overlay`` serves the public tree through BrowserTestKit once; its findings (including unavailable browser tooling)
    go to ``overlay.md`` beside ``overlay-<width>.png`` in ``output_dir``. Returns the findings for strict/report callers."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        found = page_overlay(model, actual, site_root=site_root, pictures=output_dir)
    except Exception as exc:                                            # no Playwright, no Chromium: not laid is a finding too
        found = [f"⚠️ 重ねられない: {type(exc).__name__}: {str(exc).splitlines()[0] if str(exc) else ''}"]
    if title is None:
        heading = re.search(r"<title\b[^>]*>(.*?)</title>", model, re.S | re.I)
        title = unescape(re.sub(r"<[^>]+>", "", heading[1])) if heading else actual.name
    (output_dir / "overlay.md").write_text(
        f"## 🧪 型 × 実物: {title}\n\n" + ("".join(f"- {line}\n" for line in found) or "✅ 重なる\n"), encoding="utf-8")
    return found


@_from_entry
def _guide_rank(part: dict) -> int:
    """🗂 Where a guide's tab, or a block of its 🧩 tab, stands: the tabs 🧩 機能一覧 (or 📚 機能全一覧) · 🔬 検証ガイド · 🎞 GIF デモ, the
    sections 📥 取得 · ▶️ 実行 (every 🧩 opens with them), each in ``_PAGE_WORDS``'s words; then the repository's own, in their order."""
    keys = ("guide-features", "guide-verify", "guide-gif") if "label" in part else ("guide-get", "guide-run")
    name = part.get("label", part.get("title") if part.get("type") == "section" else None)
    if "label" in part and name == _PAGE_WORDS["guide-results"][0]:
        return 1
    words = [_PAGE_WORDS[key][0] for key in keys]
    return 0 if name == "📚 機能全一覧" else words.index(name) if name in words else len(words)


@_from_entry
def guide_model(spec: Any, repository: str | None = None, *, module_base: str | None = None) -> str:
    """🧱 The 型 of a guide: what PSWB places for ``spec`` the same way for every repository — the icon, title, description and badges
    (what the guide says of itself), the tabs in the guide's order (``_guide_rank``: 🧩 first, there even when the spec has none)
    with the 🧩 tab's sections — 📥 取得 · ▶️ 実行 (there even when the spec lacks them), then the spec's own (titles only: a section's
    content, and the other tabs', is the repository's) — then what stands below the tabs (the links; a page without the guide's tabs keeps its blocks, the badges first), with the way
    back for ``repository``. ``page_overlay`` lays it over the guide
    ``guide_site`` built from the same spec (its ``guide.page.json``)."""
    if not isinstance(spec, dict) or spec.get("schema") != pagelib.PAGE_SCHEMA or not isinstance(spec.get("blocks"), list):
        raise ValueError(f"expected schema {pagelib.PAGE_SCHEMA} with blocks")
    blocks = spec["blocks"]
    tabs = next((b for b in blocks if isinstance(b, dict) and b.get("type") == "tabs" and b.get("id") == "guide"), None)
    placed = [b for b in blocks if isinstance(b, dict) and b.get("type") == "badges"][:1]
    if tabs:
        ordered, dots = sorted(tabs["tabs"], key=_guide_rank), [{"type": "text", "text": "…"}]
        if _guide_rank(ordered[0]):
            ordered = [{"label": _PAGE_WORDS["guide-features"][0], "blocks": []}, *ordered][:pagelib._TABS_MAX]
        opens = [_PAGE_WORDS[key][0] for key in ("guide-get", "guide-run")]
        titles = opens + [b["title"] for b in sorted(ordered[0]["blocks"], key=_guide_rank) if b.get("type") == "section" and b["title"] not in opens]
        placed.append({"type": "tabs", "id": "guide", "tabs": [{"label": tab["label"], "blocks": dots} for tab in ordered]})
        placed[-1]["tabs"][0]["blocks"] = [{"type": "section", "title": title, "blocks": dots} for title in titles]
        placed += blocks[blocks.index(tabs) + 1:]
    else:                                                               # no guide tabs: the page is its blocks, the badges first
        placed += [b for b in blocks if b not in placed]
    page = pagelib.page_document({**{k: spec[k] for k in ("schema", "title", "theme", "description", "icon", "favicon") if k in spec}, "blocks": placed}, module_base=module_base)
    return pagelib.add_back_nav(page, repository, chrome=True) if repository else page


@_from_entry
def name_overlay(name: str, page: str) -> list[str]:
    """🏷 Where a page's names do not lie on ``name``, the one definition (a ``COMPONENTS`` title, a guide's title, a 🧰 card): its
    ``<title>`` holds it and its own heading (the first h1, else the h2 a tool's panel opens with) is it, each read without emoji, marks
    and spaces. [] when they agree."""
    bare = lambda text: re.sub(r"[\W_]+", "", unescape(re.sub(r"<[^>]+>", "", text)))
    title = re.search(r"<title>(.*?)</title>", page, re.S)
    heading = re.search(r"<h1\b[^>]*>(.*?)</h1>", page, re.S) or re.search(r'class="ui-panel\b[^"]*"[^>]*>\s*<h2\b[^>]*>(.*?)</h2>', page, re.S)
    said = lambda m: " ".join(unescape(re.sub(r"<[^>]+>", "", m[1])).split()) if m else ""
    found = []
    if not title or bare(name) not in bare(title[1]):
        found.append(f"🏷 <title>「{said(title)}」≠「{name}」")
    if heading and bare(heading[1]) != bare(name):
        found.append(f"🏷 見出し「{said(heading)}」≠「{name}」")
    return found


@_from_entry
def _overlay_inspect_page(
    context: Any, url: str, model: str, *, is_model: bool, origin: str, timeout_error: type[Exception],
) -> tuple[Any, dict, list[str]]:
    def asset_url(value: str) -> str:
        return value.removeprefix(origin)    # stable diagnostics, without the temporary loopback port

    last, errors = context.new_page(), []
    if is_model:
        def model_document(route):
            request = route.request
            if request.is_navigation_request() and request.frame == last.main_frame:
                route.fulfill(status=200, content_type="text/html; charset=utf-8", body=model)
            else:
                route.continue_()
        context.route(lambda target: target == url, model_document)
    last.on("response", lambda response: errors.append(f"⚠️ 資産 HTTP {response.status} {asset_url(response.url)}")
            if response.status >= 400 else None)
    last.on("requestfailed", lambda request: errors.append(f"⚠️ 資産 requestfailed {asset_url(request.url)}: {request.failure}"))
    last.on("pageerror", lambda error: errors.append(f"⚠️ JavaScript {error}"))
    last.add_init_script("""window.__pswbLoadErrors = [];
      addEventListener("error", event => {
        const el = event.target;
        if (el instanceof HTMLScriptElement || el instanceof HTMLLinkElement)
          window.__pswbLoadErrors.push(el.src || el.href);
      }, true);""")
    try:
        last.goto(url, wait_until="load", timeout=15000)
        last.evaluate("() => { for (const img of document.images) img.loading = 'eager'; }")
        last.wait_for_function("document.fonts.status === 'loaded' && [...document.images].every(img => img.complete)", timeout=10000)
        last.wait_for_load_state("networkidle", timeout=10000)
    except timeout_error as exc:
        errors.append(f"⚠️ 読み込み未完了: {str(exc).splitlines()[0]}")
    broken = last.evaluate("""() => [...document.images].filter(img => (img.currentSrc || img.getAttribute('src') || img.srcset)
      && (!img.complete || img.naturalWidth === 0)).map(img => img.currentSrc || img.src || img.srcset)""")
    errors += [f"⚠️ 資産 画像を読み込めない {asset_url(src)}" for src in broken]
    errors += [f"⚠️ 資産 resource load {asset_url(src)}" for src in last.evaluate("window.__pswbLoadErrors")]
    return last, overlay_frame(last), errors


@_from_entry
def page_overlay(model: str, actual: str | Path, *, site_root: Path | str | None = None,
                 widths: Sequence[int] = (360, 1280), pictures: Path | str | None = None) -> list[str]:
    """🧪 Lay the 型 ``model`` (the page PSWB places for the definition, e.g. ``guide_model``) over the 実物 ``actual`` (the page as built)
    in Chromium (``launch_chromium``) at each width, each page in its own browser context (nothing kept between them), and say where they do not lie on each other: 🌐 the
    language, 🧱 the order of the parts (the header, the icon, the heading, the description, the badges, each tab, the open tab's sections,
    what stands below, the foot), 🏷 each part's words as shown (a tab, a section's heading, the door's current page), 📐 each part's box beyond 8 px (above the open tab and
    the fixed parts whole, the rest by their left and right edges) and 🏷 a ``<title>`` that does not hold the heading (``name_overlay``),
    and 💥 where the 実物 lays two parts on each other (``overlay_collisions``: the children of one parent in the flow). [] when they
    coincide. A ``Path`` actual is served with its assets by BrowserTestKit's ``btk.serve_static`` from ``site_root`` (default:
    its parent). The model replaces only that URL's document in its own context: relative URLs, existing <base> and location.pathname
    keep their published meaning. HTML strings still work as standalone pages. HTTP errors, failed requests, JavaScript exceptions,
    broken images and incomplete loading are findings even when both pages fail alike. ``pictures``: a folder for
    ``overlay-<width>.png``, the 実物 with the 型's boxes on it (🟩 dashed lies on it, 🟥 off) and the 実物's own extra parts (🟥).
    Playwright and BrowserTestKit are optional browser-test dependencies, imported only here."""
    if site_root is not None and not isinstance(actual, Path):
        raise ValueError("site_root requires actual to be a Path")
    source = actual.resolve() if isinstance(actual, Path) else None
    root = Path(site_root).resolve() if site_root is not None else source.parent if source is not None else None
    if source is not None:
        if not source.is_relative_to(root):
            raise ValueError("actual must be inside site_root")
        if not source.is_file():
            raise ValueError("actual must be an existing HTML file")
    from btk import serve_static
    from btklib.element_overlay import overlay_collisions
    from btklib.gif_recorder import launch_chromium
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
    found = []
    with tempfile.TemporaryDirectory(prefix="pswb-overlay-") as tmp:
        if source is None:
            root, source = Path(tmp), Path(tmp) / "index.html"
            source.write_text(actual, encoding="utf-8")
        with serve_static(root) as origin, sync_playwright() as pw:
            url = origin + "/" + quote(source.relative_to(root).as_posix(), safe="/")
            browser = launch_chromium(pw)
            try:
                for width in widths:
                    frames = []
                    for name in ("型", "実物"):
                        context = browser.new_context(viewport={"width": width, "height": 800})
                        try:
                            last, frame, errors = _overlay_inspect_page(
                                context, url, model, is_model=(name == "型"),
                                origin=origin, timeout_error=PlaywrightTimeoutError,
                            )
                            frames.append(frame)
                            found += [f"{width}px {name} {line}" for line in dict.fromkeys(errors)]
                            if name == "型":
                                continue
                            said, marks = _overlay_compare(*frames)
                            bumped, crashes = overlay_collisions(frames[1]["groups"])
                            found += [f"{width}px {line}" for line in said + bumped]
                            marks += crashes
                            if pictures is not None:
                                Path(pictures).mkdir(parents=True, exist_ok=True)
                                last.evaluate("""marks => { for (const [[x, y, w, h, fixed], bad] of marks) { const d = document.createElement("div");
                                  Object.assign(d.style, {position: fixed ? "fixed" : "absolute", left: x + "px", top: y + "px", width: w + "px", height: h + "px",
                                    boxSizing: "border-box", border: bad ? "3px solid #d32f2f" : "2px dashed #2e7d32", pointerEvents: "none", zIndex: 2147483647});
                                  document.documentElement.append(d); } }""", marks)
                                last.screenshot(path=str(Path(pictures) / f"overlay-{width}.png"))
                        finally:
                            context.close()
            finally:
                browser.close()
    return found


@_from_entry
def overlay_frame(page: Any) -> dict:
    """📐 What ``page_overlay`` reads from a page open in Playwright (``page``, as it stands: a page that needs its Python answered or a
    case chosen first is read after that): ``lang``, ``title``, the top of the open tab (``panel``), the ``slots`` it lays the 型 by
    (``[{key, name, box}]``, box ``[x, y, w, h, fixed]`` in page pixels) and the ``groups`` of boxes that sit beside each other
    (``[[name, box], …]``: one parent's children in the flow) that ``overlay_collisions`` looks at."""
    return page.evaluate(_OVERLAY_READ)


_OVERLAY_READ = asset_text("overlay-read.js")


@_from_entry
def _overlay_compare(model: dict, actual: dict) -> tuple[list[str], list]:
    """``page_overlay``'s reading of two frames: its lines, and the boxes to draw on the 実物 — each of the 型's parts with whether it is
    off (one below the open tab at the 実物's height: only its edges are the 型's) and each of the 実物's own parts the 型 has not (off)."""
    said, marks = [], []
    if model["lang"] != actual["lang"]:
        said.append(f"🌐 言語 型 {model['lang']} · 実物 {actual['lang']}")
    keys = [[slot["key"] for slot in frame["slots"]] for frame in (model, actual)]
    if keys[0] != keys[1]:
        said.append(f"🧱 並び 型 {' › '.join(keys[0])} · 実物 {' › '.join(keys[1])}")
    seen, pairs = {}, {}
    for j, slot in enumerate(actual["slots"]):
        seen[slot["key"]] = seen.get(slot["key"], -1) + 1
        pairs[(slot["key"], seen[slot["key"]])] = j
    seen, used = {}, set()
    for slot in model["slots"]:
        seen[slot["key"]] = seen.get(slot["key"], -1) + 1
        j = pairs.get((slot["key"], seen[slot["key"]]))
        if j is None:
            marks.append([slot["box"], True])
            continue
        used.add(j)
        other, bad = actual["slots"][j], False
        if slot["name"] != other["name"]:
            bad = True
            said.append(f"🏷 {slot['key']} 型「{slot['name']}」· 実物「{other['name']}」")
        (x, y, w, h, fixed), (ox, oy, ow, oh, _) = slot["box"], other["box"]
        whole = fixed or model["panel"] is None or y + h <= model["panel"]
        if any(abs(a - b) > 8 for a, b in [(x, ox), (x + w, ox + ow)] + ([(y, oy), (y + h, oy + oh)] if whole else [])):
            bad = True
            said.append(f"📐 {slot['key']}{' ' + slot['name'] if slot['name'] else ''} 型 {[round(v) for v in (x, y, w, h)]} · 実物 {[round(v) for v in (ox, oy, ow, oh)]}")
        marks.append([slot["box"] if whole else [x, oy, w, oh, fixed], bad])
    heading = next((slot["name"] for slot in actual["slots"] if slot["key"] == "heading"), None)
    if heading:
        said += [line for line in name_overlay(heading, f"<title>{escape(actual['title'])}</title>") if line.startswith("🏷 <title>")]
    return said, marks + [[slot["box"], True] for j, slot in enumerate(actual["slots"]) if j not in used]


@_from_entry
def _brand_icons(brand: str, site: Path, cacherecycle: Any, root: Path, log: Any) -> None:
    """♻️ guide_site's ``brand``: CaChereCyCle's ``sync`` of the icon and favicon into ``site``, the workflow's own command."""
    import tomllib

    def declared_cli(provider: Path) -> Path | None:
        manifest = provider / "pyproject.toml"
        if not manifest.is_file():
            return None
        with manifest.open("rb") as config:
            entry = tomllib.load(config).get("project", {}).get("scripts", {}).get("cacherecycle")
        if entry is None:
            return None
        module, sep, function = entry.partition(":")
        if not sep or not module.isidentifier() or function != "main":
            raise ValueError("Invalid CaChereCyCle console entry")
        path = provider / (module + ".py")
        if not path.is_file():
            raise FileNotFoundError(path)
        return path

    with tempfile.TemporaryDirectory(prefix="pswb-cacherecycle-") as clone:
        if cacherecycle:
            explicit = Path(cacherecycle)
            cli = explicit if explicit.is_file() else None
        else:
            near = (root, root / ".cacherecycle", root.resolve().parent / "CaChereCyCle")
            cli = next((path for provider in near if (path := declared_cli(provider)) is not None), None)
            if cli is None:
                fetched = subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/myon-bioinformatics/CaChereCyCle", clone],
                                         capture_output=True)
                cli = declared_cli(Path(clone)) if fetched.returncode == 0 else None
        if cli is None:
            if log:
                print(f"♻️ {brand}: no declared CaChereCyCle console entry: no brand icons", file=log)
            return
        site.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, "-S", str(cli), "sync", f"icon.png={brand}.icon", f"favicon.png={brand}.favicon",
                        *(f"icon-{n}.png={brand}.icon@{n}:opaque" for n in (180, 192, 512)), "--cache", str(site)],
                       check=True, stdout=subprocess.DEVNULL)
        (site / ".cacherecycle.json").unlink(missing_ok=True)


@_from_entry
def add_features(spec: Any, module: str | os.PathLike[str], *, timeout: float = 30) -> dict:
    """🧩 ``spec`` (pswb-page/1) whose 🧩 機能一覧 tab starts with every feature of the Python file ``module``.

    ⌨️ CLI: each argparse command with its help and options, read by running the file only up to its first
    ``parse_args`` (nothing after it runs; no CLI → no section). 🐍 Python: every name in ``__all__`` (or, without it,
    each public function and class) with the first line of its docstring, read without importing. One tab holds it all:
    the sections (titled "全 N …") go at the top of the hand-written 🧩 機能一覧 tab (any tab whose label has 機能), above
    its highlights, after the sections of files added before, and replace this file's own on a second call — unless the
    tab already names every command and name, which needs no full list. Without such a tab they become a 🧩 機能一覧 tab;
    a page without tabs gets them at its end, titled 🧩 機能一覧. Returns a new spec; ``spec`` is not changed."""
    path = Path(module)
    resolved = path.resolve()
    try:
        display = resolved.relative_to(Path.cwd().resolve()).as_posix()
        source_key = display
    except ValueError:
        display = path.name
        source_key = "sha256:" + hashlib.sha256(os.fsencode(resolved)).hexdigest()
    sections, names = _feature_module(path, timeout=timeout, display=display)
    return _put_features(spec, sections, names=names, source_key=source_key)


@_from_entry
def _feature_cli(path: Path, argv: list[str], *, timeout: float, required: bool) -> dict | None:
    try:
        done = subprocess.run(
            [sys.executable, "-c", _FEATURES_SHIM, str(path.resolve()), *argv],
            capture_output=True, text=True, encoding="utf-8", timeout=timeout,
            stdin=subprocess.DEVNULL, cwd=None if required else path.resolve().parent, check=False,
        )
        if done.returncode:
            raise ValueError(done.stderr.strip().splitlines()[-1] if done.stderr.strip() else f"exit {done.returncode}")
        cli = json.loads(done.stdout.strip().splitlines()[-1]) if done.stdout.strip() else None
        if not cli:
            raise ValueError("no argparse parser captured")
        return cli
    except (subprocess.TimeoutExpired, OSError, ValueError, IndexError) as exc:
        if required:
            invocation = " ".join([str(path), *argv])
            raise ValueError(f"feature CLI extraction failed for {invocation}: {exc}") from exc
        return None


@_from_entry
def _feature_cli_section(cli: dict, prog: str, *, qualify: bool) -> dict:
    if cli["commands"]:
        def cell(text: str, opts: list, aliases: list[str]) -> str:
            flags = " ".join(full if qualify else short for full, _, short in opts)
            alias_text = "別名: " + ", ".join(aliases) if qualify and aliases else ""
            return " ".join(part for part in (text, alias_text, f"⚙️ {flags}" if flags else "") if part)

        rows = [[name, cell(text, opts, aliases)] for name, text, opts, aliases in cli["commands"]]
        if cli["options"]:
            rows.insert(0, [_PAGE_WORDS["feat-shared"][0], cell("", cli["options"], [])])
        return {"type": "section", "title": _PAGE_WORDS["feat-commands"][0].format(prog, len(cli["commands"])),
                "blocks": [{"type": "table", "headers": [_PAGE_WORDS["feat-command"][0], _PAGE_WORDS["feat-about-options"][0]], "rows": rows}]}
    if cli["options"]:
        return {"type": "section", "title": _PAGE_WORDS["feat-options"][0].format(prog, len(cli["options"])),
                "blocks": [{"type": "table", "headers": [_PAGE_WORDS["feat-option"][0], _PAGE_WORDS["feat-about"][0]],
                            "rows": [[full, text] for full, text, _ in cli["options"]]}]}
    return {"type": "section", "title": _PAGE_WORDS["feat-none"][0].format(prog), "blocks": []}


@_from_entry
def _feature_module(path: Path, *, timeout: float, cli_argv: list[list[str]] | None = None,
                    entry: Path | None = None, namespaces: bool = False,
                    display: str, qualify: bool = False) -> tuple[list[dict], list[str]]:
    label, rows = _features_api(path.read_text(encoding="utf-8"), namespaces=namespaces)
    sections, names = [], []
    for argv in ([[]] if cli_argv is None else cli_argv):
        cli = _feature_cli(entry or path, argv, timeout=timeout, required=cli_argv is not None)
        if cli is None:
            continue
        prog = " ".join([entry.as_posix() if entry else display, *argv])
        if cli["commands"] or cli["options"] or qualify:
            sections.append(_feature_cli_section(cli, prog, qualify=qualify))
        names.extend([name for name, _, _, _ in cli["commands"]] or
                     [short.split()[0] for _, _, short in cli["options"]])
    if rows:
        module = f"Python · {display}" if qualify else display
        sections.append({"type": "section", "title": _PAGE_WORDS[label][0].format(module, len(rows)),
                         "blocks": [{"type": "table", "headers": [_PAGE_WORDS["feat-name"][0], _PAGE_WORDS["feat-about"][0]], "rows": rows}]})
        names.extend(row[0].split(" ", 1)[1].removesuffix("()") for row in rows)
    return sections, names


@_from_entry
def _put_features(spec: Any, sections: list[dict], *, names: list[str] | None = None,
                  source_key: str | None = None) -> dict:
    spec = json.loads(json.dumps(spec))
    if not isinstance(spec, dict) or not isinstance(spec.get("blocks"), list):
        raise ValueError("add_features: spec is a pswb-page/1 object with blocks")
    if not sections:
        return spec
    if source_key is not None:
        for section in sections:
            section["_feature_source"] = source_key

    def keep(block: Any) -> bool:
        return not isinstance(block, dict) or (source_key is not None and block.get("_feature_source") != source_key)

    def put(blocks: list) -> list:
        """This file's sections where its old ones were, else after the full lists already at the top."""
        old = next((i for i, b in enumerate(blocks) if not keep(b)), None)
        blocks = [b for b in blocks if keep(b)]
        at = old if old is not None else next((i for i, b in enumerate(blocks) if not (isinstance(b, dict) and "_feature_source" in b)), len(blocks))
        return blocks[:at] + sections + blocks[at:]

    tabs = next((b for b in spec["blocks"] if isinstance(b, dict) and b.get("type") == "tabs"), None)
    if tabs is None:
        for section in sections:
            section["title"] = f"🧩 機能一覧 · {section['title']}"
        spec["blocks"] = [b for b in spec["blocks"] if keep(b)] + sections
        return spec
    every = tabs.setdefault("tabs", [])
    labels = [str(t.get("label", "")) if isinstance(t, dict) else "" for t in every]
    hand = next((i for i, label in enumerate(labels) if "機能" in label), None)
    if hand is None:
        every.append({"label": _PAGE_WORDS["guide-features"][0], "blocks": sections})
        return spec
    tab = every[hand]
    if names is not None and not any("_feature_source" in b for b in tab.get("blocks", []) if isinstance(b, dict)):
        if all(name in json.dumps(tab, ensure_ascii=False) for name in names):   # ✅ the hand-written list names everything
            return spec
    tab["blocks"] = put(tab.get("blocks", []))
    return spec


@_from_entry
def _feature_config_path(value: Any) -> Path:
    if not isinstance(value, str) or not value:
        raise ValueError("features config requires a repository-relative Python path")
    path = Path(value)
    if path.is_absolute() or path.suffix != ".py" or not path.resolve().is_relative_to(Path.cwd()):
        raise ValueError(f"invalid features config path: {value}")
    return path


@_from_entry
def _feature_config_sections(config: Any, *, timeout: float = 30) -> list[dict]:
    if not isinstance(config, list) or not config:
        raise ValueError("features config must be a non-empty list of sources")
    sections = []
    for item in config:
        if not isinstance(item, dict) or set(item) - {"source", "cli", "entry", "namespaces"}:
            raise ValueError("invalid features config source")
        path = _feature_config_path(item.get("source"))
        cli = item.get("cli", [])
        namespaces = item.get("namespaces", False)
        if (not isinstance(cli, list) or any(not isinstance(argv, list) or
                any(not isinstance(arg, str) for arg in argv) for argv in cli)
                or not isinstance(namespaces, bool) or ("entry" in item and not cli)):
            raise ValueError(f"invalid features config options for {path}")
        entry = _feature_config_path(item["entry"]) if "entry" in item else None
        found, _ = _feature_module(path, timeout=timeout, cli_argv=cli, entry=entry,
                                   namespaces=namespaces, display=path.as_posix(), qualify=True)
        if not found:
            raise ValueError(f"no public API or CLI extracted from {path}")
        sections.extend(found)
    return sections
