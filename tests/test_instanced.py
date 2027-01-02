"""🧊 インスタンス化描画部品の契約テスト。"""
import pytest

from pswlib.instanced import instanced_plan, instanced_script, instanced_validate


def test_same_shape_and_material_share_one_draw_call():
    spec = {"id": "room", "instances": [
        {"shape": "chair", "position": [i, 0, 0]} for i in range(8000)]}
    plan = instanced_plan(spec)
    assert plan["instances"] == 8000
    assert plan["draw_calls"] == 1
    assert plan["draw_calls_without_instancing"] == 8000
    assert len(plan["groups"][0]["transforms"]) == 8000


def test_groups_split_by_shape_and_material_in_first_seen_order():
    plan = instanced_plan({"id": "x", "instances": [
        {"shape": "chair", "material": "wood"},
        {"shape": "table"},
        {"shape": "chair", "material": "steel"},
        {"shape": "chair", "material": "wood", "position": [1, 2, 3]},
    ]})
    assert [(g["shape"], g["material"]) for g in plan["groups"]] == [
        ("chair", "wood"), ("table", "default"), ("chair", "steel")]
    assert plan["draw_calls"] == 3


def test_transform_defaults_and_isotropic_scale():
    entry = instanced_validate({"id": "x", "instances": [
        {"shape": "box", "scale": 2}]})
    item = entry["instances"][0]
    assert item["position"] == [0.0, 0.0, 0.0]
    assert item["rotation"] == [0.0, 0.0, 0.0]
    assert item["scale"] == [2.0, 2.0, 2.0]
    assert item["material"] == "default"


def test_invalid_specs_are_rejected():
    for spec in ({"id": "x", "instances": []},
                 {"id": "x", "instances": [{"shape": "bad key!"}]},
                 {"id": "x", "instances": [
                     {"shape": "box", "position": [0, 0]}]},
                 {"id": "x", "instances": [
                     {"shape": "box", "scale": [1, float("inf"), 1]}]},
                 {"id": "x", "instances": [
                     {"shape": "box", "color": "red"}]}):
        with pytest.raises(ValueError):
            instanced_validate(spec)


def test_script_builds_instanced_mesh_per_group():
    script = instanced_script()
    assert "new THREE.InstancedMesh" in script
    assert "setMatrixAt" in script
    assert "window.uiInstanced" in script
