"""Single checkout-local bootstrap for the locked cli_args provider (CI/tests only)."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
_NAME = "pysaiyanweboo_vendor_cli_args"


def _load_cli_args():
    source = (ROOT / "vendor/cli_args.py").resolve(strict=True)
    if _NAME in sys.modules:
        loaded = sys.modules[_NAME]
        origin = getattr(loaded, "__file__", None)
        if not isinstance(origin, (str, Path)) or Path(origin).resolve() != source:
            raise ImportError(f"module name already bound to another source: {_NAME}")
        return loaded
    spec = spec_from_file_location(_NAME, source)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load Python source: {source}")
    module = module_from_spec(spec)
    sys.modules[_NAME] = module
    try:
        spec.loader.exec_module(module)
        if sys.modules.get(_NAME) is not module:
            raise ImportError(f"module changed its registered identity: {_NAME}")
    except BaseException:
        sys.modules.pop(_NAME, None)
        raise
    return module


cli_args = _load_cli_args()
