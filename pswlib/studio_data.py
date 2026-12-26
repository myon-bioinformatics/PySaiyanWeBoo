"""Shared controls for a studio's intermediate data, not a format parser.

Consumers supply original/projection text and explicit file actions. Existing
page chrome adopts the copy target and file controls; no new history, network
access, persistence, or extension registry is introduced here.
"""
from __future__ import annotations

import re
from collections.abc import Mapping

from ironlib.html_structure import tag

_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")


def _id(value: str) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError("invalid studio data identifier")
    return value


def studio_data_view_parts(
    scope: str,
    views: Mapping[str, str],
    *,
    label: str = "🔍 中間データ",
    preview: str = "📄 仕上がり（プレビュー）",
    copy_label: str = "中間データ",
    selector_id: str | None = None,
) -> tuple[str, str]:
    """One selector and one copyable view, which a workspace may place apart."""
    scope = _id(scope)
    selector_id = _id(selector_id) if selector_id is not None else scope + "-intermediate"
    if not isinstance(views, Mapping) or not views:
        raise ValueError("at least one intermediate view is required")
    opts = [tag("option", preview, attrs={"value": ""})]
    opts.extend(tag("option", name, attrs={"value": _id(key)}) for key, name in views.items())
    picker = tag(
        "div", tag("label", label, attrs={"for": selector_id}),
        tag("select", *opts, attrs={"id": selector_id, "class": "ui-input", "data-studio-data-select": True}),
    )
    view = tag("pre", attrs={"id": selector_id + "-view", "hidden": True, "tabindex": "0",
                            "data-studio-data-text": True, "data-chrome-copy": copy_label})
    return picker, view


def studio_data_html(
    scope: str,
    views: Mapping[str, str],
    *,
    label: str = "🔍 中間データ",
    preview: str = "📄 仕上がり（プレビュー）",
    copy_label: str = "中間データ",
    open_accept: str = "",
    open_label: str = "開く",
    saves: Mapping[str, str] | None = None,
) -> str:
    """Render the usual selector, literal copy target and optional open/save rows.

    The empty value returns to the preview. Format-specific adapters own the
    text for each other value, the file validation, and the output filename.
    """
    children = list(studio_data_view_parts(scope, views, label=label, preview=preview, copy_label=copy_label))
    actions = []
    if open_accept:
        ident = scope + "-open-data"
        actions.append(tag(
            "label", open_label, " ",
            tag("input", attrs={"id": ident, "type": "file", "accept": open_accept, "class": "ui-input",
                                "data-studio-data-open": True, "data-chrome-io": open_label}),
        ))
    for key, name in (saves or {}).items():
        actions.append(tag("button", name, attrs={"type": "button", "class": "ui-button",
                                                  "data-studio-data-save": _id(key), "data-chrome-io": name}))
    if actions:
        children.append(tag("div", *actions, attrs={"class": "ui-studio-row"}))
    return tag("div", *children, attrs={"data-studio-data": scope})


def studio_data_client_js() -> str:
    """Bind a particular panel; format handlers remain in the caller."""
    return r"""
function bindStudioData(panel, {
  read, open, save, onError = err => { throw err; },
  select = panel.querySelector("[data-studio-data-select]"),
  text = panel.querySelector("[data-studio-data-text]"), observe = true,
}) {
  let version = 0;
  const report = (err, turn) => { if (turn === version) onError(err); };
  const clear = () => {
    // Remove the old copy target before waiting for conversion or leaving the view.
    ++version;
    text.hidden = true;
    text.textContent = "";
  };
  const refresh = context => {
    clear();
    const turn = version, key = select.value;
    if (!key || !Array.from(select.options).some(option => option.value === key)) return;
    const show = value => {
      if (turn !== version || key !== select.value) return;
      if (value == null) return;
      if (typeof value !== "string") throw new TypeError("studio data must be text");
      text.textContent = value;
      text.hidden = false;
    };
    try {
      const value = read(key, context);
      if (value && typeof value.then === "function")
        return Promise.resolve(value).then(show).catch(err => report(err, turn));
      show(value);
    } catch (err) { report(err, turn); }
  };
  if (observe) select.addEventListener("change", () => refresh());
  const run = async (handler, value) => {
    try { await handler(value); }
    catch (err) { onError(err); }
  };
  const input = panel.querySelector("[data-studio-data-open]");
  if (input && open) input.addEventListener("change", () => {
    const file = input.files?.[0];
    input.value = "";
    if (file) void run(open, file);
  });
  if (save) for (const control of panel.querySelectorAll("[data-studio-data-save]"))
    control.addEventListener("click", () => void run(save, control.dataset.studioDataSave));
  refresh.clear = clear;
  if (observe) refresh();
  return refresh;
}
"""
