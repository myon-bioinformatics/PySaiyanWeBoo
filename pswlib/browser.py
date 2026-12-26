"""Connect caller-supplied browser modules to HTML authored in Python.

PSWB owns the DOM boundary, not module acquisition, storage, build, versioning,
cross-runtime dispatch or the imported module's lifecycle.
"""
from collections.abc import Mapping
import json

import pysaiyanweboo as ui
from ironlib.html_structure import tag, trusted_html

__all__ = ["mount_html"]


def _js_string(value: str) -> str:
    # JSON string syntax is valid JS; do not expose HTML raw-text delimiters.
    return json.dumps(value, ensure_ascii=True).replace("<", "\\u003c")


def mount_html(name: str, *children, id: str, module: str, entry: str,
               args=(), attrs: Mapping | None = None, nonce: str | None = None) -> str:
    """Render a root and call an existing ES-module export as entry(root, *args).

    The caller supplies a reviewed local module path, export name and JSON
    arguments. Normal children are escaped; tag() results compose directly.
    No fetch, package registry, resolver, generated runtime or asset copying.
    The module owns event listeners, state and cleanup. Serve the module and
    the document over HTTP(S); inline initialization obeys the host's CSP.
    Each invocation requires a unique DOM id in the final document.
    """
    key = ui._element_id(id)
    if not isinstance(module, str):
        raise ValueError("module must be a local path")
    ui._require_local_script_path(module, label="module")
    if not module.startswith(("./", "../", "/")):
        module = "./" + module
    if not isinstance(entry, str) or not entry.strip():
        raise ValueError("entry must name an ES-module export")
    if not isinstance(args, (list, tuple)):
        raise TypeError("args must be a list or tuple")
    payload = json.dumps(args, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    if attrs is not None and not isinstance(attrs, Mapping):
        raise TypeError("attrs must be a mapping")
    attributes = dict(attrs or {})
    if any(isinstance(k, str) and k.lower() in ("id", "data-pswb-args") for k in attributes):
        raise ValueError("id and data-pswb-args belong to mount_html")
    attributes.update({"id": key, "data-pswb-args": payload})
    root = tag(name, *children, attrs=attributes)
    source = (f"import * as provider from {_js_string(module)};\n"
              f"const root = document.getElementById({_js_string(key)});\n"
              f"provider[{_js_string(entry)}](root, ...JSON.parse(root.getAttribute('data-pswb-args')));\n")
    return trusted_html(root + ui.module_script(source, nonce=nonce))
