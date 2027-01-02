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

道具定義の作法は艦隊のMCP実装（MAKIMONO）に寄せる。説明には
何を返すかと制約（キー不要、読み取り専用など）を書き、入力
スキーマは ``type: object``・``properties``・``required`` を明示し、
広告にない引数は受け付けない（``additionalProperties: False`` を
既定で補う）。秘密（token等）は引数として受け取らない。
"""
from __future__ import annotations

import json

__all__ = ["webmcp_script", "new_tool_shape", "legacy_tool_shape",
           "validate_tool", "validate_tools"]

# 🧰 道具定義として受け付けるキー。実行関数はJS側でのみ意味を持つ。
_KEYS = frozenset(("name", "title", "description", "inputSchema",
                   "outputSchema", "readOnly", "exposedToOrigins"))

# 🔐 秘密は道具の引数にしない（MAKIMONOの作法: token引数を置かず、
# スキーマに現れないことをテストで守る）。部分一致で拾う。
_SECRET_WORDS = ("token", "password", "secret", "api_key", "apikey",
                 "authorization")


def _check_schema(key: str, schema: dict) -> dict:
    """スキーマの骨格を検査し、入力側は広告外引数を閉じて返す。"""
    if schema.get("type", "object") != "object":
        raise ValueError(f"{key} type must be object")
    props = schema.get("properties", {})
    if not isinstance(props, dict):
        raise ValueError(f"{key} properties must be a dict")
    required = schema.get("required", [])
    if not isinstance(required, list) or not all(
            isinstance(item, str) for item in required):
        raise ValueError(f"{key} required must be a list of strings")
    missing = [item for item in required if item not in props]
    if missing:
        raise ValueError(f"{key} required not in properties: {missing}")
    if key == "inputSchema":
        secret = [name for name in props if any(
            word in name.lower() for word in _SECRET_WORDS)]
        if secret:
            raise ValueError(f"secret-like input properties: {secret}")
        schema = {"additionalProperties": False, **schema}
    return schema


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
    tool = dict(tool)
    if "title" in tool and (not isinstance(tool["title"], str)
                            or not tool["title"].strip()):
        raise ValueError("title must be a non-empty string")
    for key in ("inputSchema", "outputSchema"):
        if key in tool:
            if not isinstance(tool[key], dict):
                raise ValueError(f"{key} must be a dict")
            tool[key] = _check_schema(key, tool[key])
    if "readOnly" in tool and not isinstance(tool["readOnly"], bool):
        raise ValueError("readOnly must be a bool")
    if "exposedToOrigins" in tool:
        origins = tool["exposedToOrigins"]
        if not isinstance(origins, list) or not all(
                isinstance(item, str) and item.startswith("https://")
                and "/" not in item[len("https://"):]
                for item in origins):
            raise ValueError(
                "exposedToOrigins must be https origins without a path")
    return tool


def validate_tools(tools: list) -> list:
    """道具の束を検査する。同名の重複は登録前に拒否する。"""
    checked = [validate_tool(tool) for tool in tools]
    names = [tool["name"] for tool in checked]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise ValueError(f"duplicate tool names: {duplicates}")
    return checked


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
function closedSchema(schema) {
  return schema ? {additionalProperties: false, ...schema} : schema;
}
function newShape(tool) {
  const nl = {description: tool.description};
  for (const k of ["title", "inputSchema", "outputSchema"]) {
    if (tool[k] !== undefined) nl[k] = k === "inputSchema" ? closedSchema(tool[k]) : tool[k];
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
    if (tool[k] !== undefined) shape[k] = k === "inputSchema" ? closedSchema(tool[k]) : tool[k];
  }
  if (tool.readOnly !== undefined) shape.annotations = {readOnlyHint: tool.readOnly};
  return shape;
}
const SECRET_WORDS = ["token", "password", "secret", "api_key", "apikey", "authorization"];
export function webmcpToolProblem(tool) {
  if (!tool || !String(tool.name ?? "").trim()) return "tool name must be non-empty";
  if (!String(tool.description ?? "").trim()) return "tool description must be non-empty";
  const props = tool.inputSchema?.properties ?? {};
  for (const name of Object.keys(props)) {
    if (SECRET_WORDS.some((word) => name.toLowerCase().includes(word))) {
      return `secret-like input property: ${name}`;
    }
  }
  return null;
}
export async function registerWebMcpTool(tool, options = {}) {
  const problem = webmcpToolProblem(tool);
  if (problem) {
    const error = new Error(problem);
    if (options.onerror) options.onerror(error);
    return {registered: false, host: webmcpHost(), error};
  }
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
  const seen = new Set();
  for (const tool of tools) {
    if (seen.has(tool?.name)) {
      const error = new Error(`duplicate tool name: ${tool.name}`);
      if (options.onerror) options.onerror(error);
      results.push({registered: false, host: webmcpHost(), error});
      continue;
    }
    seen.add(tool?.name);
    results.push(await registerWebMcpTool(tool, options));
  }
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
