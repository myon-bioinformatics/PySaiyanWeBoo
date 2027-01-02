"""Browser JS/CSS data of features that live in pswlib, kept as package data under ``pswlib/assets/`` (#710).

``pysaiyanweboo`` reads these files while it builds its ``_JS``/``_CSS`` tables, so an installed
wheel and the sdist must carry ``pswlib/assets/`` (``[tool.setuptools.package-data]``).
"""
from __future__ import annotations

from importlib.resources import files
from functools import cache


def asset_text(name: str) -> str:
    """The exact text of ``pswlib/assets/<name>`` (UTF-8, newlines kept as stored)."""
    return files(__package__).joinpath("assets", name).read_bytes().decode("utf-8")


@cache
def _word_catalog() -> dict[str, dict[str, tuple[str, ...]]]:
    """The two shared word groups are one native TOON asset, read once."""
    from ironlib.json_structure import parse_toon
    data = parse_toon(asset_text("words.toon"))
    if not isinstance(data, dict) or set(data) != {"chrome", "page"}:
        raise ValueError("words.toon must contain the chrome and page groups")
    out = {}
    for group, words in data.items():
        if not isinstance(words, dict) or any(not isinstance(key, str) or not isinstance(value, list) or not all(isinstance(word, str) for word in value) for key, value in words.items()):
            raise ValueError(f"invalid words.toon group: {group}")
        out[group] = {key: tuple(value) for key, value in words.items()}
    return out


def asset_words(group: str) -> dict[str, tuple[str, ...]]:
    """Return one independent mapping of the canonical shared word group."""
    return _word_catalog()[group].copy()
