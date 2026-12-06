"""Single checkout-local bootstrap for the locked cli_args provider (CI/tests only)."""

import runpy, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_NAME = "pysaiyanweboo_vendor_cli_args"


def _load_cli_args():
    """vendor/cli_args.py as _NAME, loaded and source-checked by its own load_vendored (its README bootstrap)."""
    source = ROOT / "vendor/cli_args.py"
    load = getattr(sys.modules.get(_NAME), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
    return load(_NAME, source)


cli_args = _load_cli_args()
