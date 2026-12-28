"""Run BrowserTestKit's platform_probe from this checkout (#710).

``render_document`` moved to ``pswlib.page``, and the pinned BrowserTestKit still calls
``pysaiyanweboo.render_document``. Bind that function on the entry module for this process only,
then run the probe. ``pysaiyanweboo.py`` itself does not re-export it.
"""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import pysaiyanweboo as ui  # noqa: E402

if not hasattr(ui, "render_document"):
    from pswlib.page import render_document  # noqa: E402

    ui.render_document = render_document

runpy.run_module("btklib.platform_probe", run_name="__main__")
