"""BrowserTestKit platform adapter descriptions (btk-platform-adapter/1) that PySaiyanWeBoo prints, split out of pysaiyanweboo.py (#710).

``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.btk_adapters``.
"""

from __future__ import annotations

import json
from typing import Any

from pswlib.assets import asset_text

# --- Platform adapters: where each page is checked on a real browser (BrowserTestKit's btk-platform-adapter/1) --------------------------------
# BrowserTestKit's platform_probe.py opens a page in an OS x browser x device environment, checks that its key elements fit the screen without overflow, overlap
# or clipping at several widths, and that a real click (a tap on touch profiles) changes one thing the page promises. The adapter says only what is app-owned:
# the selectors and that one postcondition. Written here from Python (nothing is committed as JSON); ``--btk-adapter ID --url URL`` prints one. Pages that only
# link elsewhere (the front page, the examples index) have no state to observe and no adapter.
# A <select> is not listed as an element: WebKit reports its scrollWidth wider than its clientWidth, which the probe reads as clipping (seen on WebKit 27 on Linux),
# so a select is covered through its label.

BTK_ADAPTER_BASE = "http://127.0.0.1:8000/examples/"

BTK_ADAPTERS: dict[str, dict[str, Any]] = json.loads(asset_text("btk-adapters.json"))

def btk_adapter_url(spec: dict[str, Any], base: str = BTK_ADAPTER_BASE) -> str:
    """The page address for an adapter spec: ``base`` + the page, then ``#fragment`` when the spec opens at an anchor (so everything it checks is on the first screen)."""
    return base + spec["page"] + ("#" + spec["fragment"] if spec.get("fragment") else "")

def btk_adapter(adapter_id: str, url: str | None = None) -> dict[str, Any]:
    """The ``btk-platform-adapter/1`` for one of ``BTK_ADAPTERS``; ``url`` replaces the default local address (``BTK_ADAPTER_BASE`` + the page)."""
    try:
        spec = BTK_ADAPTERS[adapter_id]
    except KeyError:
        raise ValueError(f"unknown adapter: {adapter_id!r}; one of {', '.join(sorted(BTK_ADAPTERS))}") from None
    return {"schema": "btk-platform-adapter/1", "id": adapter_id, "url": url or btk_adapter_url(spec), "elements": list(spec["elements"]), "click": dict(spec["click"])}
