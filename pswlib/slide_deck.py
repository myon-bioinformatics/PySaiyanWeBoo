"""Slide decks: validation, text, parsing, templates, edits, native layers and the stored-zip PPTX writer, split out of pysaiyanweboo.py (#710).

``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.slide_deck``.
"""

from __future__ import annotations

from typing import Any

# 📽️ Several scenes of the image studio as one deck (Ironmate's one slide editor, first written there): 1 to 20
# scenes of one size and a title, kept as JSON, pages added, copied, deleted and moved. The refusals are the page's text
# (Japanese), as ``StudioError``. 🏭 This is the ability to build a studio: 🐍 the Office XML is written by Ironmate's
# ``page_ooxml.deck_pptx`` (vendored in pswlib/), into a package shell the consumer supplies; in the page, Ironmate's slide studio writes it.
SLIDE_DECK_SCHEMA = "ironmate-slide-deck/1"

_SLIDE_DECK_LIMIT = 32 * 1024 * 1024

def slide_deck_validate(deck: Any) -> dict[str, Any]:
    """The deck if it is well formed, as a copy: ``{"schema": "ironmate-slide-deck/1", "title", "slides": [scene, ...]}`` with 1 to 20
    scenes (``studio_validate``) of one width and height, at most 32 MiB as JSON, a title of at most 200 characters (``Ironmate``
    when left out). A text box that says nothing about wrapping wraps."""
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    from pswlib.studio import _stu_need, js_json, studio_validate   # 🖌️ #717: the studio lives in pswlib/studio.py
    _stu_need(isinstance(deck, dict) and deck.get("schema") == SLIDE_DECK_SCHEMA and isinstance(deck.get("slides"), list)
              and 1 <= len(deck["slides"]) <= 20, "スライドは1〜20枚です。")
    size, slides = 0, []
    for scene in deck["slides"]:
        size += len(js_json(scene).encode("utf-8", "surrogatepass"))
        _stu_need(size <= _SLIDE_DECK_LIMIT, "全スライドは32MiB以下にしてください。")
        checked = studio_validate(scene)
        for layer in checked["layers"]:
            if layer["kind"] == "text" and not layer.get("mono") and "wrap" not in layer:
                layer["wrap"] = True
        slides.append(checked)
    _stu_need(all(scene["width"] == slides[0]["width"] and scene["height"] == slides[0]["height"] for scene in slides), "全スライドを同じ幅・高さにしてください。")
    title = deck["title"] if isinstance(deck.get("title"), str) else "Ironmate"
    _stu_need(sourceslib.utf16_length(title) <= 200, "資料名は200文字以下です。")
    return {"schema": SLIDE_DECK_SCHEMA, "title": title, "slides": slides}

def slide_deck_text(deck: Any) -> str:
    """The checked deck as JSON, the file the pages save and open (at most 32 MiB)."""
    from pswlib.studio import _stu_need, js_json   # 🖌️ #717: the studio lives in pswlib/studio.py
    text = js_json(slide_deck_validate(deck))
    _stu_need(len(text.encode("utf-8", "surrogatepass")) <= _SLIDE_DECK_LIMIT, "全スライドは32MiB以下にしてください。")
    return text

def slide_deck_parse(text: Any) -> dict[str, Any]:
    """The deck in a saved file (``slide_deck_text``), checked."""
    from pswlib.studio import _stu_need, studio_parse   # 🖌️ #717: the studio lives in pswlib/studio.py
    _stu_need(isinstance(text, str) and len(text.encode("utf-8", "surrogatepass")) <= _SLIDE_DECK_LIMIT, "全スライドJSONは32MiB以下です。")
    return slide_deck_validate(studio_parse(text))

def slide_template(width: Any = 1280, height: Any = 720, title: str = "スライドのタイトル", body: str = "ここに本文を入力します。") -> dict[str, Any]:
    """A scene with a title and a body, two text boxes that wrap: a deck from pages of text is
    ``{"schema": SLIDE_DECK_SCHEMA, "slides": [slide_template(1280, 720, title, body) for title, body in pages]}``."""
    from pswlib.studio import STUDIO_SCHEMA, studio_validate   # 🖌️ #717: the studio lives in pswlib/studio.py
    def text(layer_id: str, value: str, x: Any, y: Any, w: Any, h: Any, size: Any, bold: bool) -> dict[str, Any]:
        return {"id": layer_id, "kind": "text", "name": layer_id, "x": x, "y": y, "w": w, "h": h, "rotation": 0, "opacity": 1, "text": value,
                "fill": "#000000", "fontSize": max(4, size), "font": "sans", "mono": False, "bold": bold, "wrap": True}
    return studio_validate({"schema": STUDIO_SCHEMA, "width": width, "height": height, "background": "#FFFFFF", "layers": [
        text("title", title, width * 0.075, height * 0.08, width * 0.85, height * 0.16, width * 0.045, True),
        text("body", body, width * 0.075, height * 0.3, width * 0.85, height * 0.55, width * 0.027, False)]})

def slide_deck_edit(deck: Any, action: str, active: int = 0) -> tuple[dict[str, Any], int]:
    """One page operation, ``(deck, page to show next)``: ``"add"`` (a blank page of the deck's size after page ``active``),
    ``"duplicate"``, ``"delete"``, ``"up"`` or ``"down"``. The deck comes back checked; a 21st page is refused, the last page is
    never deleted and the ends do not wrap (the deck and the page stay as they are)."""
    from pswlib.studio import STUDIO_SCHEMA, _stu_need, studio_clone   # 🖌️ #717: the studio lives in pswlib/studio.py
    deck = slide_deck_validate(deck)
    slides = deck["slides"]
    _stu_need(type(active) is int and 0 <= active < len(slides), "スライドの位置が不正です。")
    if action in ("add", "duplicate"):
        _stu_need(len(slides) < 20, "スライドは最大20枚です。")
        slides.insert(active + 1, {"schema": STUDIO_SCHEMA, "width": slides[0]["width"], "height": slides[0]["height"], "background": "#FFFFFF", "layers": []}
                      if action == "add" else studio_clone(slides[active]))
        return deck, active + 1
    if action == "delete":
        if len(slides) > 1:
            del slides[active]
        return deck, min(active, len(slides) - 1)
    _stu_need(action in ("up", "down"), "スライドの操作が不正です。")
    index = active + (-1 if action == "up" else 1)
    if not 0 <= index < len(slides):
        return deck, active
    slides[active], slides[index] = slides[index], slides[active]
    return deck, index

def slide_layer_native(layer: dict[str, Any]) -> bool:
    """Whether the layer is a plain shape or text box, which a slide file can keep editable, and not something only a picture can
    carry: rectangles, ellipses, triangles, text that is not a stamp, arrows with a triangular head (Ironmate's ``deck_layer_native``)."""
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib.page_ooxml import deck_layer_native   # 🏷 Ironmate's deck writer (fixed-SHA vendor)
    return deck_layer_native(layer)

def zip_stored(files: dict[str, Any]) -> bytes:
    """A ZIP of ``files`` (name to text or bytes) in their order, stored without compression, UTF-8 names, one fixed date
    (2000-01-01), so the same files give the same bytes; at most 32 MiB (Ironmate's ``zip_stored``)."""
    from pswlib.studio import StudioError   # 🖌️ #717: the studio lives in pswlib/studio.py
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib import page_ooxml   # 🏷 Ironmate's deck writer (fixed-SHA vendor)
    try:
        return page_ooxml.zip_stored(files)
    except ValueError as error:
        raise StudioError(str(error)) from None

def slide_deck_pptx(deck: Any, shell: dict[str, str], image_for_layer: Any = None) -> dict[str, Any]:
    """The deck as a PPTX: ``{"data": bytes, "native", "images", "slides"}``. ``shell`` is the empty package the slides go into, part
    name to text (content types, presentation, master, layout, theme; Ironmate makes its own with PptxGenJS). The deck is checked
    here and its text laid out by ``studio_text_layout`` (a browser that measures real glyphs may break lines elsewhere); 🐍 Ironmate's
    ``deck_pptx`` writes the Office XML. Text boxes, rectangles, ellipses, triangles and arrows stay editable and are counted in
    ``native``; for any other layer ``image_for_layer(layer, scene)`` gives PNG bytes, and equal pictures are stored once."""
    from pswlib.studio import StudioError, studio_arrow_geometry, studio_clone, studio_text_layout   # 🖌️ #717: the studio lives in pswlib/studio.py
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib import page_ooxml   # 🏷 Ironmate's deck writer (fixed-SHA vendor)
    deck = slide_deck_validate(deck)
    picture = (lambda layer, scene: image_for_layer(studio_clone(layer), scene)) if callable(image_for_layer) else None
    try:
        return page_ooxml.deck_pptx(deck, shell, picture, text_lines=studio_text_layout, arrow_points=lambda l: studio_arrow_geometry(
            l["w"], l["h"], l.get("headSize", 28), l.get("headPlacement", "tip"))["points"])
    except ValueError as error:
        if isinstance(error, StudioError):
            raise
        raise StudioError(str(error)) from None
