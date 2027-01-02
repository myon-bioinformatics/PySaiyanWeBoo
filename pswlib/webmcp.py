"""🧭 WebMCP登録の汎用部品（stdlibのみ、新規依存なし）。

ページの道具をブラウザのエージェントへ登録する入口は移行中である。
改訂版（Chrome 162出荷申請中）は ``window.toolManager.registerTool()``
であり、説明やスキーマは ``naturalLanguageProperties`` の下へ入る。
旧入口 ``document.modelContext.registerTool()`` は説明やスキーマを
最上位に置き、Chrome 166で削除予定である。どちらか一方だけへ登録すると、
もう一方の環境では道具が届かない。

本部品は登録を一箇所へ寄せる。呼び出し側は道具の定義（名前、説明、
入力・出力スキーマ、読み取り専用かどうか、実行関数）を渡すだけであり、
特定の道具には依存しない。どちらの入口も無い環境では何も壊さず、
登録できなかったことを戻り値で知らせる。

限界: 改訂版は仕様草案であり、実ブラウザでの登録は未確認である。
登録の成否は戻り値と ``onerror`` で観測できる形にしてある。
"""
from __future__ import annotations

import json

__all__ = ["webmcp_script", "new_tool_shape", "legacy_tool_shape",
           "validate_tool"]

# 🧰 道具定義として受け付けるキー。実行関数はJS側でのみ意味を持つ。
_KEYS = frozenset(("name", "title", "description", "inputSchema",
                   "outputSchema", "readOnly", "exposedToOrigins"))


def validate_tool(tool: dict) -> dict:
    """道具定義を検査し、正規化した辞書を返す。

    ``name`` と空でない ``description`` は必須である。未知のキーは
    黙って落とさず拒否する（綴り違いを登録失敗として後で知るより早い）。
    """
    if not isinstance(tool, dict):
        raise ValueError("tool must be a dict")
    unknown = set(tool) - _KEYS
    if unknown:
        raise ValueError(f"unknown tool keys: {sorted(unknown)}")
    name = tool.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("tool name must be a non-empty string")
    description = tool.get("description")
    if not isinstance(description, str) or not description.strip():
        raise ValueError("tool description must be a non-empty string")
    for key in ("inputSchema", "outputSchema"):
        if key in tool and not isinstance(tool[key], dict):
            raise ValueError(f"{key} must be a dict")
    if "readOnly" in tool and not isinstance(tool["readOnly"], bool):
        raise ValueError("readOnly must be a bool")
    return dict(tool)


def new_tool_shape(tool: dict) -> dict:
    """改訂版 ``window.toolManager`` 向けの形（実行関数を除く）。

    説明・スキーマ・注釈は ``naturalLanguageProperties`` の下へ入る。
    ここへ入れ忘れた道具はエージェントに見えないため、変換は本部品が担う。
    """
    tool = validate_tool(tool)
    nl: dict = {"description": tool["description"]}
    for key in ("title", "inputSchema", "outputSchema"):
        if key in tool:
            nl[key] = tool[key]
    if "readOnly" in tool:
        nl["annotations"] = {"readOnlyHint": tool["readOnly"]}
    shape: dict = {"name": tool["name"], "naturalLanguageProperties": nl}
    if "exposedToOrigins" in tool:
        shape["exposedToOrigins"] = tool["exposedToOrigins"]
    return shape


def legacy_tool_shape(tool: dict) -> dict:
    """旧 ``document.modelContext`` 向けの形（実行関数を除く）。

    説明・スキーマは最上位、読み取り専用は ``annotations.readOnlyHint``。
    """
    tool = validate_tool(tool)
    shape: dict = {"name": tool["name"], "description": tool["description"]}
    for key in ("title", "inputSchema", "outputSchema"):
        if key in tool:
            shape[key] = tool[key]
    if "readOnly" in tool:
        shape["annotations"] = {"readOnlyHint": tool["readOnly"]}
    return shape


_JS = r"""
export function webmcpHost() {
  if (typeof window !== "undefined" && window.toolManager) return "toolManager";
  if (typeof document !== "undefined" && document.modelContext) return "modelContext";
  return null;
}
function newShape(tool) {
  const nl = {description: tool.description};
  for (const k of ["title", "inputSchema", "outputSchema"]) {
    if (tool[k] !== undefined) nl[k] = tool[k];
  }
  if (tool.readOnly !== undefined) nl.annotations = {readOnlyHint: tool.readOnly};
  const shape = {name: tool.name, naturalLanguageProperties: nl, execute: tool.execute};
  if (tool.exposedToOrigins !== undefined) shape.exposedToOrigins = tool.exposedToOrigins;
  if (tool.signal !== undefined) shape.signal = tool.signal;
  return shape;
}
function legacyShape(tool) {
  const shape = {name: tool.name, description: tool.description, execute: tool.execute};
  for (const k of ["title", "inputSchema", "outputSchema"]) {
    if (tool[k] !== undefined) shape[k] = tool[k];
  }
  if (tool.readOnly !== undefined) shape.annotations = {readOnlyHint: tool.readOnly};
  return shape;
}
export async function registerWebMcpTool(tool, options = {}) {
  const host = webmcpHost();
  if (!host) return {registered: false, host: null};
  try {
    if (host === "toolManager") {
      const t = {...tool, signal: options.signal ?? tool.signal};
      await window.toolManager.registerTool(newShape(t));
    } else {
      const opts = {};
      if (options.signal ?? tool.signal) opts.signal = options.signal ?? tool.signal;
      if (tool.exposedToOrigins) opts.exposedTo = tool.exposedToOrigins;
      await document.modelContext.registerTool(legacyShape(tool), opts);
    }
    return {registered: true, host};
  } catch (error) {
    if (options.onerror) options.onerror(error);
    return {registered: false, host, error};
  }
}
export async function registerWebMcpTools(tools, options = {}) {
  const results = [];
  for (const tool of tools) results.push(await registerWebMcpTool(tool, options));
  return results;
}
"""


def webmcp_script() -> str:
    """登録ヘルパーを定義する ``<script type="module">`` 断片。

    呼び出し側は同じモジュール内で ``registerWebMcpTool(tool)`` を呼ぶか、
    断片のJSを自前のモジュールへ取り込む。入口が無い環境では
    ``{registered: false, host: null}`` が返り、例外は投げない。
    """
    return '<script type="module">' + _JS + "</script>"


def _demo_tool() -> dict:  # pragma: no cover - 形の実例
    return {"name": "example", "description": "実例の道具",
            "inputSchema": {"type": "object", "properties": {}},
            "readOnly": True}


if __name__ == "__main__":  # pragma: no cover
    print(json.dumps(new_tool_shape(_demo_tool()), ensure_ascii=False))
    print(json.dumps(legacy_tool_shape(_demo_tool()), ensure_ascii=False))
