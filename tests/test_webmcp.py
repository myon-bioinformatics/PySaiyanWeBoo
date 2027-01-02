"""WebMCP登録部品の契約テスト。"""
import pytest

from pswlib.webmcp import (legacy_tool_shape, new_tool_shape,
                           validate_tool, webmcp_script)

TOOL = {"name": "search_items", "title": "検索",
        "description": "項目を検索する",
        "inputSchema": {"type": "object",
                        "properties": {"q": {"type": "string"}}},
        "outputSchema": {"type": "object", "properties": {}},
        "readOnly": True, "exposedToOrigins": ["https://example.com"]}


def test_new_shape_nests_natural_language_properties():
    shape = new_tool_shape(TOOL)
    assert shape["name"] == "search_items"
    nl = shape["naturalLanguageProperties"]
    assert nl["description"] == "項目を検索する"
    assert nl["inputSchema"] == TOOL["inputSchema"]
    assert nl["annotations"] == {"readOnlyHint": True}
    assert shape["exposedToOrigins"] == ["https://example.com"]
    assert "description" not in shape


def test_legacy_shape_keeps_flat_fields():
    shape = legacy_tool_shape(TOOL)
    assert shape["description"] == "項目を検索する"
    assert shape["inputSchema"] == TOOL["inputSchema"]
    assert shape["annotations"] == {"readOnlyHint": True}
    assert "naturalLanguageProperties" not in shape
    assert "exposedToOrigins" not in shape


def test_validate_rejects_missing_and_unknown():
    with pytest.raises(ValueError):
        validate_tool({"description": "x"})
    with pytest.raises(ValueError):
        validate_tool({"name": "x", "description": "  "})
    with pytest.raises(ValueError):
        validate_tool({"name": "x", "description": "y", "descripton": "z"})
    with pytest.raises(ValueError):
        validate_tool({"name": "x", "description": "y", "readOnly": "yes"})


def test_script_registers_through_either_host():
    script = webmcp_script()
    assert "window.toolManager.registerTool" in script
    assert "document.modelContext.registerTool" in script
    assert "naturalLanguageProperties" in script
    assert "registered: false" in script  # 入口が無い環境でも壊さない


def test_minimal_tool():
    shape = new_tool_shape({"name": "ping", "description": "応答する"})
    assert shape == {"name": "ping",
                     "naturalLanguageProperties": {"description": "応答する"}}
