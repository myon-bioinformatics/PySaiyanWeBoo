"""Bounded presentation MathML for native browser rendering, not a TeX engine."""
from __future__ import annotations

from xml.etree import ElementTree as ET

_NAMESPACE = "http://www.w3.org/1998/Math/MathML"
_TOKENS = frozenset(("mi", "mn", "mo", "mtext"))
_ARITY = {"mfrac": 2, "msup": 2, "msub": 2, "mroot": 2, "munder": 2,
          "mover": 2, "msubsup": 3, "munderover": 3}
_GROUPS = frozenset(("math", "mrow", "msqrt", "mtable", "mtr", "mtd"))
_TABLE_CHILD = {"mtable": "mtr", "mtr": "mtd"}
_MAX_BYTES = 16384
_MAX_NODES = 256
_MAX_DEPTH = 24


def mathml_fence_html(source: str) -> str:
    """Validate a small presentation subset and emit native display MathML.

    No arbitrary attributes, foreign markup, URL, DTD, entity declaration,
    processing instruction, script or layout engine. XML syntax and escaping
    are delegated to ElementTree; math typography belongs to the browser.
    """
    if not isinstance(source, str):
        raise ValueError("MathML fence requires text")
    try:
        size = len(source.encode("utf-8"))
    except UnicodeError as exc:
        raise ValueError("invalid UTF-8 MathML") from exc
    if size > _MAX_BYTES or "<!" in source or "<?" in source:
        raise ValueError("invalid or oversized MathML fence")
    try:
        root = ET.fromstring(source)
    except (ET.ParseError, RecursionError) as exc:
        raise ValueError("invalid MathML XML") from exc

    namespace = "{" + _NAMESPACE + "}" if root.tag == "{" + _NAMESPACE + "}math" else ""
    if root.tag != namespace + "math":
        raise ValueError("MathML requires a math root")
    if root.attrib not in ({}, {"display": "block"}):
        raise ValueError("unsupported MathML root attributes")

    nodes = 0

    def copy(node, depth, parent=None):
        nonlocal nodes
        nodes += 1
        if nodes > _MAX_NODES or depth > _MAX_DEPTH:
            raise ValueError("MathML structural limit exceeded")
        tag = node.tag.removeprefix(namespace) if isinstance(node.tag, str) else ""
        if node.tag != namespace + tag or (tag not in _TOKENS and
                tag not in _ARITY and tag not in _GROUPS):
            raise ValueError("unsupported MathML element")
        if depth and (tag == "math" or node.attrib):
            raise ValueError("unsupported nested MathML attributes or root")
        if (tag in ("mtr", "mtd") and _TABLE_CHILD.get(parent) != tag
                or parent in _TABLE_CHILD and tag != _TABLE_CHILD[parent]):
            raise ValueError("invalid MathML table nesting")
        children = list(node)
        if (node.tail or "").strip():
            raise ValueError("unexpected MathML tail text")
        result = ET.Element(tag)
        if tag in _TOKENS:
            if children or not (node.text or "").strip():
                raise ValueError("MathML token requires text only")
            result.text = node.text
        else:
            if (node.text or "").strip() or not children:
                raise ValueError("MathML container requires child elements")
            if tag in _ARITY and len(children) != _ARITY[tag]:
                raise ValueError("incorrect MathML child count")
            result.extend(copy(child, depth + 1, tag) for child in children)
        return result

    safe = copy(root, 0)
    safe.set("xmlns", _NAMESPACE)
    safe.set("display", "block")
    return ET.tostring(safe, encoding="unicode", method="xml")
