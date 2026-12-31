"""The component registry: COMPONENTS, component CSS, component_parts, component documents and the component command, split out of pysaiyanweboo.py (#710).

``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.components``.
"""

from __future__ import annotations

import json
import re
import sys
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Sequence

from pswlib.assets import asset_text
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import guide as guidelib  # 📘 #710: guide sites live in pswlib/guide.py
from pswlib import study_media as studylib  # 📖 #710: study cards live in pswlib/study_media.py
from pswlib import parts as partslib  # 🧱 #710: page parts live in pswlib/parts.py
from pswlib.shared import _shared_module_import, module_script

COMPONENTS: dict[str, dict[str, Any]] = {name: {**part, "css": tuple(part["css"]), "js": tuple(part["js"]), **({"imports": {module: tuple(bindings) for module, bindings in part["imports"].items()}} if "imports" in part else {})} for name, part in json.loads(asset_text("components.json")).items()}

def _quiz_css(*_: Any, **__: Any) -> str:
    from pswlib.quiz import quiz_css   # ❓ #711 Phase 4: the quiz lives in pswlib/quiz.py

    return quiz_css()

def _gaze_avatar_css(*_: Any, **__: Any) -> str:
    from pswlib.round_face import GAZE_AVATAR_CSS   # 🙂 #711 Phase 3: the gaze avatar lives in pswlib/round_face.py

    return GAZE_AVATAR_CSS

def _showcase_css(*a: Any, **__: Any) -> str:
    from pswlib.showcase import showcase_css, showcase_validate   # 🎨 #711 Phase 4: the showcase lives in pswlib/showcase.py

    return showcase_css(showcase_validate(a[0]))

# Stylesheets that are built rather than stored: the spec (the first argument) decides them.
_COMPONENT_CSS = {"showcase_css": _showcase_css,
                  "front_css": lambda *a: __import__("pswlib.site", fromlist=["front_css"]).front_css(), "gaze_avatar_css": _gaze_avatar_css, "tabs_css": lambda *a, **k: pagelib.tabs_css(),
                  "mode_panels_css": lambda *a, **k: studylib.mode_panels_css(), "study_css": lambda *a, **k: studylib.study_css(),
                  "quiz_css": _quiz_css,
                  "views_css": lambda *a, **k: ".ui-view-index{display:grid;gap:8px;padding:0;list-style:none}"
                                               ".ui-view-frame{display:block;width:100%;height:calc(100dvh - 72px);border:0}"
                                               ".ui-view-tabs{display:flex;gap:8px;align-items:center;overflow-x:auto;max-width:100%;padding:8px}"
                                               ".ui-view-tabs[hidden]{display:none}.ui-view-tabs a{flex:none;white-space:nowrap;min-height:44px}"
                                               ".ui-view-tabs a[aria-current=page]{font-weight:bold;outline:2px solid currentColor;outline-offset:-2px}"
                                               # 🧹 the views' tabs and page blocks: their rules once here, not in each view (_view_once)
                                               + "".join(t for t in (pagelib._TABS_CSS, pagelib._PAGE_FRAGMENT_CSS, *k.get("shared_css", ()))
                                                         if any(t in (v.get("document") or "") for v in (a[0] if a else ())))}

class _ViewSheetMarker(HTMLParser):
    """Find a sheet's actual markup; attr order and closedby do not matter."""
    found = False

    def handle_starttag(self, tag, attrs):
        if tag == "dialog" and any(name == "data-ui-sheet" for name, _ in attrs):
            self.found = True


def _view_sheet_controls(html: str) -> bool:
    if re.search(r"\bui-menu-", html):  # the existing native menu uses sheet.js for fragment links
        return True
    if "data-ui-sheet" not in html:
        return False
    reader = _ViewSheetMarker()
    reader.feed(html)
    return reader.found


def component_parts(name: str, /, *args: Any, module_base: str | None = None, **kwargs: Any) -> dict[str, str]:
    """``{"html", "css", "js"}`` of one component of COMPONENTS: the HTML its builder makes from ``args``/``kwargs`` (a spec, a dial's numbers),
    every stylesheet it needs (its own sheets too, though bundled_css() holds them: add_part() puts it on a page without the bundle), and the
    module source that binds it (it mounts itself when the page loads). Another repository calls this from Python and places the three where
    its page wants them. With ``module_base`` (relative to the final document or site-root relative), import the component's declared
    dependencies from ``module_base/js/``. The host serves the matching files. Other component source stays inline."""
    return _component_parts(name, args, kwargs, module_base=module_base, bundled=False)

def _js_join(sources: Sequence[str]) -> str:
    """🔗 Modules as one script (a part's modules, joined): a helper a later one carries (``_js_take``'s lines) that an earlier one already
    declares, the same lines, exported or not, is said once, so the module reads (a module running alone still carries its own); so is a
    one-line ``const`` / ``let`` it carries along (records.js's KANA tables in the chrome)."""
    out = ""
    for code in sources:
        for block in re.findall(r"^(?:async )?function \w+\(.*(?:\n[ \t].*)*(?:\n\})?\n|^(?:const|let) \w+=.*;\n", code, re.M):
            if (re.search(rf"^{re.escape(block)}", out, re.M) if block.startswith(("const ", "let "))   # a top-level line, not a body's
                    else block in out or "export " + block in out):
                code = code.replace(block, "", 1)
        out += code
    return out

def _component_source(part: dict[str, Any], module_base: str | None) -> str:
    """Shared component sources for both component_parts() and a declarative page host."""
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    imports = part.get("imports", {})
    return _js_join([_shared_module_import(module_base, name, imports[name])
                     if module_base is not None and name in imports else sourceslib.js_source(name)
                     for name in part["js"]])

def _component_parts(name: str, args: tuple[Any, ...], kwargs: dict[str, Any], *, module_base: str | None, bundled: bool) -> dict[str, str]:
    """component_parts(); with ``bundled`` the page already holds bundled_css(), so only the sheets a builder makes are added."""
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    try:
        part = COMPONENTS[name]
    except KeyError:
        raise ValueError(f"unknown component: {name}; one of {', '.join(COMPONENTS)}") from None
    if part.get("spec") and args:
        if part["spec"] == "showcase_validate":                              # 🎨 #711 Phase 4: the showcase lives in pswlib/showcase.py
            from pswlib.showcase import showcase_validate

            args = (showcase_validate(args[0]), *args[1:])
        elif part["spec"] == "steps_validate":                              # 🤖 #710: runbooks live in pswlib/runbook.py
            from pswlib.runbook import steps_validate

            args = (steps_validate(args[0]), *args[1:])
        else:
            spec_fn = getattr(partslib, part["spec"]) if hasattr(partslib, part["spec"]) else globals()[part["spec"]]
            args = (spec_fn(args[0]), *args[1:])
    if part["html"] == "imagestudio_html":                                  # 🖌️ #717: the image studio's HTML lives in pswlib/studio.py
        from pswlib.studio import imagestudio_html

        html = imagestudio_html(*args, **kwargs)
    elif part["html"] == "gaze_avatar_html":                                # 🙂 #711 Phase 3: the gaze avatar lives in pswlib/round_face.py
        from pswlib.round_face import gaze_avatar_html

        html = gaze_avatar_html(*args, **kwargs)
    elif part["html"] == "journal_html":                                   # 🧾 #711 Phase 4: the journal lives in pswlib/journal.py
        from pswlib.journal import journal_html

        html = journal_html(*args, **kwargs)
    elif part["html"] == "quiz_html":                                      # ❓ #711 Phase 4: the quiz lives in pswlib/quiz.py
        from pswlib.quiz import quiz_html

        html = quiz_html(*args, **kwargs)
    elif part["html"] == "chat_html":                                      # 💬 #711 Phase 4: the chat lives in pswlib/chat.py
        from pswlib.chat import chat_html

        html = chat_html(*args, **kwargs)
    elif part["html"] == "showcase_html":                                  # 🎨 #711 Phase 4: the showcase lives in pswlib/showcase.py
        from pswlib.showcase import showcase_html

        html = showcase_html(*args, **kwargs)
    elif part["html"] == "coordinates_html":                               # 📍 #710: the coordinate tool lives in pswlib/coordinates.py
        from pswlib.coordinates import coordinates_html

        html = coordinates_html(*args, **kwargs)
    elif part["html"] == "door_html":                                      # 🚪 #710: Door-to-Door lives in pswlib/doors.py
        from pswlib.doors import door_html

        html = door_html(*args, **kwargs)
    elif part["html"] == "source_panel_html":                              # 🔎 #710: the source panel lives in pswlib/doors.py
        from pswlib.doors import source_panel_html

        html = source_panel_html(*args, **kwargs)
    elif part["html"] == "pylab_html":                                     # 🐍 #710: the Python lab lives in pswlib/pylab.py
        from pswlib.pylab import pylab_html

        html = pylab_html(*args, **kwargs)
    elif part["html"] == "steps_html":                                    # 🤖 #710: runbooks live in pswlib/runbook.py
        from pswlib.runbook import steps_html

        html = steps_html(*args, **kwargs)
    elif part["html"] == "views_html":                                    # 🪟 #710: views live in pswlib/views.py
        from pswlib.views import views_html

        html = views_html(*args, **kwargs)
    elif part["html"] == "tabs_html":                                     # 📄 #710: page documents live in pswlib/page.py
        from pswlib.page import tabs_html

        html = tabs_html(*args, **kwargs)
    elif part["html"] == "chrome_html":                                   # 🧰 #710: the page chrome lives in pswlib/chrome.py
        from pswlib.chrome import chrome_html

        html = chrome_html(*args, **kwargs)
    elif hasattr(__import__("pswlib.tool_screens", fromlist=["tool_screen_html"]), part["html"]):   # 🧰 #710: tool screens live in pswlib/tool_screens.py
        from pswlib import tool_screens

        html = getattr(tool_screens, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.controls", fromlist=["dial_html"]), part["html"]):   # 🎛️ #710: page controls live in pswlib/controls.py
        from pswlib import controls

        html = getattr(controls, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.study_media", fromlist=["study_html"]), part["html"]):   # 📖 #710: study cards and mode panels live in pswlib/study_media.py
        from pswlib import study_media

        html = getattr(study_media, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.overlays", fromlist=["sheet_html"]), part["html"]):   # 🪟 #710: overlays live in pswlib/overlays.py
        from pswlib import overlays

        html = getattr(overlays, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.theme", fromlist=["theme_switch_html"]), part["html"]):   # 🎨 #710: themes and presets live in pswlib/theme.py
        from pswlib import theme

        html = getattr(theme, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.forms", fromlist=["button"]), part["html"]):   # 📝 #710: form controls and small parts live in pswlib/forms.py
        from pswlib import forms

        html = getattr(forms, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.parts", fromlist=["table_html"]), part["html"]):   # 🧱 #710: page parts live in pswlib/parts.py
        from pswlib import parts

        html = getattr(parts, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.diagnostics", fromlist=["repository_diagnostics_body"]), part["html"]):   # 🩺 #710: repository diagnostics live in pswlib/diagnostics.py
        from pswlib import diagnostics

        html = getattr(diagnostics, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.gif", fromlist=["gif_maker_html"]), part["html"]):   # 🎞️ #710: GIF documents live in pswlib/gif.py
        from pswlib import gif

        html = getattr(gif, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.site", fromlist=["front_html"]), part["html"]):   # 🏠 #710: the front page lives in pswlib/site.py
        from pswlib import site

        html = getattr(site, part["html"])(*args, **kwargs)
    else:
        html = globals()[part["html"]](*args, **kwargs)
    css = "".join(_COMPONENT_CSS[n](*args, **({"shared_css": kwargs.get("shared_css", ())} if n == "views_css" else {}))
                  if n in _COMPONENT_CSS else "" if bundled else sourceslib.css_source(n) for n in part["css"])
    imports = part.get("imports", {})
    if sourceslib._python_room() is None and ("pythonRoom" in imports.get("async-task.js", ()) or (name == "chrome" and "data-chat-python" in html)):
        raise ValueError(f"{name} needs pythonRoom: pswlib/makimono_pyodide.py (MAKIMONO's Pyodide room) is not beside pysaiyanweboo.py")
    js = _component_source(part, module_base)
    if name == "views":                                               # 🪟 🔦 the joined views' sheets and coachmarks: sheet.js and coachmark.js once for all (_view_once)
        js = _js_join([*(sourceslib.js_source(n) + "\n" for n, needed in (("sheet.js", _view_sheet_controls(html)), ("coachmark.js", "data-ui-coach" in html)) if needed), js])
    if name == "chrome" and "data-ui-chat" in html:                    # 💬 a chat among the header's emoji: the chat's and the sheet's styles and scripts too
        css = css + ("" if bundled else "".join(sourceslib.css_source(n) for n in (*COMPONENTS["chat"]["css"], *COMPONENTS["sheet"]["css"])))
        room = (_shared_module_import(module_base, "async-task.js", COMPONENTS["chat"]["imports"]["async-task.js"]) if module_base is not None
                else sourceslib.js_source("async-task.js") + "\n") if "data-chat-python" in html else ""   # 🐍 only a chat that Python answers needs the room
        js = _js_join([room, sourceslib.js_source("chat.js") + "\n", sourceslib.js_source("sheet.js") + "\n", js])
    if name == "chrome" and "data-ui-read" in html:                    # 🔊 the page read aloud
        from pswlib import chrome as chromelib

        css = css + ("" if bundled else sourceslib.css_source("operation-bar.css")) + chromelib.READ_ALOUD_CSS
        js = js + sourceslib._js_take("ui.js", "bindOperationBar") + chromelib.READ_ALOUD_JS + "bindReadAloud();\n"
    return {"html": html, "css": sourceslib._css_once(css), "js": js + ("\n" + part["mount"] + "\n" if part.get("mount") else "")}

def components() -> dict[str, dict[str, Any]]:
    """What each component needs, as plain data (for a listing, or for another language): its builder's name, stylesheets, modules, mount line."""
    return {name: {"html": part["html"], "css": list(part["css"]), "js": list(part["js"]), "mount": part.get("mount", ""), "classic": bool(part.get("classic"))}
            for name, part in COMPONENTS.items()}

SPEC_MAX_INPUT = 2_000_000

def _component_main(args: Any) -> str:
    """The --component CLI: the same component_parts()/component_document() calls, for Node (vendor/py_launch.cjs) and the shell."""
    if args.component == "list":
        return json.dumps(components(), ensure_ascii=False, indent=2) + "\n"
    positional: tuple[Any, ...] = ()
    if args.spec:
        if args.spec == Path("-"):
            raw = sys.stdin.buffer.read(SPEC_MAX_INPUT + 1)
            if len(raw) > SPEC_MAX_INPUT:
                raise ValueError(f"spec is larger than {SPEC_MAX_INPUT} bytes")
            text = raw.decode("utf-8")
        else:
            text = args.spec.read_text(encoding="utf-8")
        if args.spec != Path("-") and args.spec.suffix == ".toon":
            positional = (guidelib._spec_file(args.spec),)
        else:
            try:
                positional = (json.loads(text),)
            except json.JSONDecodeError:
                import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
                from ironlib.json_structure import parse_toon
                positional = (parse_toon(text),)
    kwargs: dict[str, Any] = {}
    for item in args.set:
        key, sep, value = item.partition("=")
        if not sep or not key.isidentifier():
            raise ValueError(f"--set wants KEY=VALUE, got {item!r}")
        try:
            kwargs[key] = json.loads(value)
        except ValueError:
            kwargs[key] = value
    if args.part == "page":
        return component_document(args.component, *positional, theme=args.theme, **kwargs)
    parts = component_parts(args.component, *positional, **kwargs)
    return json.dumps(parts, ensure_ascii=False) + "\n" if args.part == "json" else parts[args.part]

def component_document(name: str, /, *args: Any, document_title: str | None = None, theme: str = "modern", module_base: str | None = None,
                       **kwargs: Any) -> str:
    """📄 The one way to make a page of one component: bundled_css() (plus any sheet its builder makes), its HTML in
    ``<main class="ui-page">``, its module inline by default (``module_base`` as for component_parts(): declared dependencies from local
    assets). ``document_title`` names the page (default: the builder's ``title`` keyword, else the component's ``title``, else its name):
    🏷 the tab's title and the tool's own heading, which is its ``COMPONENTS`` title unless the page is named so (one name, ``name_overlay``).
    ``component_document("shelf")``, ``component_document("door", spec)``, ``component_document("patterns", bridge=…)``."""
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    parts = _component_parts(name, args, kwargs, module_base=module_base, bundled=True)
    script = ("<script>" + parts["js"] + "</script>" if COMPONENTS[name].get("classic") else module_script(parts["js"])) if parts["js"] else ""
    own = COMPONENTS[name].get("title")
    html = re.sub(rf"(<h[12][^>]*>){re.escape(escape(own))}(</h[12]>)", lambda m: m[1] + escape(document_title) + m[2], parts["html"], count=1) \
        if document_title and own else parts["html"]
    return pagelib.render_document(trusted_html='<main class="ui-page">' + html + "</main>" + script,
                           title=document_title or kwargs.get("title") or own or name, theme=theme, css=sourceslib.bundled_css() + parts["css"])
