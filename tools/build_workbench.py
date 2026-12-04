"""Regenerate the workbench CSS and JavaScript distributed to static-site consumers."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pysaiyanweboo import workbench_static_assets


if __name__ == "__main__":
    for name, data in workbench_static_assets().items():
        (ROOT / "workbench" / name).write_bytes(data)
