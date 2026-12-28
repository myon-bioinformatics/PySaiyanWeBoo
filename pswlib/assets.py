"""Browser JS/CSS data of features that live in pswlib, kept as package data under ``pswlib/assets/`` (#710).

``pysaiyanweboo`` reads these files while it builds its ``_JS``/``_CSS`` tables, so an installed
wheel and the sdist must carry ``pswlib/assets/`` (``[tool.setuptools.package-data]``).
"""
from __future__ import annotations

from importlib.resources import files


def asset_text(name: str) -> str:
    """The exact text of ``pswlib/assets/<name>`` (UTF-8, newlines kept as stored)."""
    return files(__package__).joinpath("assets", name).read_bytes().decode("utf-8")
