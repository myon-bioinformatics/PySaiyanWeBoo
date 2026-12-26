"""Reusable optional Python components of PySaiyanWeBoo."""
import sys
from pathlib import Path

# 🏷 Held, not owned: Ironmate's modules (HTML, MathML, XML, JSON/TOON, OOXML, SVG) sit in vendor/ironlib, pinned in
# vendor.lock.json, and are called as ironlib.*. An install has them beside pswlib; a source checkout finds them here.
_held = Path(__file__).resolve().parents[1] / "vendor"
if (_held / "ironlib").is_dir() and str(_held) not in sys.path:
    sys.path.append(str(_held))
