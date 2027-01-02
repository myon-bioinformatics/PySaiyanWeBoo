"""🧊 インスタンス化描画の汎用部品（stdlibのみ、新規依存なし）。

個別メッシュを8000個並べると、WebGPUでもWebGLでも描画回数が支配的
になり遅い。同じ8000個を少数の ``InstancedMesh`` にまとめると、
どちらも144fpsに届いた実測がある。描画方式の選択より先に、描画
回数を減らすのが効く。本部品はその「まとめ方」だけを担う。

責務分離: 形状は物体ローカル座標のまま呼び出し側（DRAgoWing等の
形状所有者）が持ち、位置・回転・尺度はインスタンスごとに分離して
渡す。本部品が担うのは、同じ形状・同じ素材の繰り返しを1グループへ
束ねる計画（描画回数 = グループ数）と、その計画から
``InstancedMesh`` を組み立てるスクリプトだけである。形状の生成、
素材、カメラ、操作は呼び出し側の責務であり、本部品はthree.jsを
同梱も読み込みもしない。

限界: 実機・実ブラウザでのfpsと見た目は未確認である。個体ごとに
色や形状が違う場合はグループが分かれ、その分だけ描画回数が増える。
"""
from __future__ import annotations

import math
import re
from typing import Any

__all__ = ["instanced_plan", "instanced_script", "instanced_validate"]

_KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
_MAX_INSTANCES = 100000


def _key(value: Any, name: str) -> str:
    if not isinstance(value, str) or not _KEY.match(value):
        raise ValueError(f"{name} is a key of letters, digits, _ and -")
    return value


def _vec(value: Any, name: str, length: int, default: tuple) -> list:
    if value is None:
        return list(default)
    if not isinstance(value, (list, tuple)) or len(value) != length \
            or any(isinstance(v, bool) or not isinstance(v, (int, float))
                   or not math.isfinite(v) for v in value):
        raise ValueError(f"{name} is {length} finite numbers")
    return [float(v) for v in value]


def instanced_validate(spec: Any) -> dict:
    """🧊 インスタンスspecを検証し、正規化した辞書を返す。

    specは ``{id, instances}``。instancesの各要素は
    ``{shape, material?, position?, rotation?, scale?}`` であり、
    shapeとmaterialは形状・素材の鍵（実体は呼び出し側が持つ）、
    positionは3数、rotationはラジアン3数、scaleは3数または1数
    （等方）である。形状は物体ローカル座標のまま、位置・回転・
    尺度だけがインスタンスごとに分かれる。
    """
    if not isinstance(spec, dict) or set(spec) - {"id", "instances"}:
        raise ValueError("an instanced spec has id and instances")
    items = spec.get("instances")
    if not isinstance(items, list) \
            or not 1 <= len(items) <= _MAX_INSTANCES:
        raise ValueError(f"instances is a list of 1..{_MAX_INSTANCES} entries")
    out = []
    for item in items:
        if not isinstance(item, dict) or set(item) - {
                "shape", "material", "position", "rotation", "scale"}:
            raise ValueError("an instance has shape, material, position, "
                             "rotation and scale")
        scale = item.get("scale")
        if isinstance(scale, (int, float)) and not isinstance(scale, bool):
            scale = [scale, scale, scale]
        out.append({
            "shape": _key(item.get("shape"), "shape key"),
            "material": _key(item.get("material", "default"),
                             "material key"),
            "position": _vec(item.get("position"), "position", 3, (0, 0, 0)),
            "rotation": _vec(item.get("rotation"), "rotation", 3, (0, 0, 0)),
            "scale": _vec(scale, "scale", 3, (1, 1, 1)),
        })
    return {"id": _key(spec.get("id"), "instanced id"), "instances": out}


def instanced_plan(spec: Any) -> dict:
    """🧊 同じ形状・同じ素材を束ねた描画計画を返す。

    描画回数はグループ数に等しい。個別メッシュのままなら描画回数は
    インスタンス数に等しいため、計画はその差も返す。グループの順序は
    初出順で安定している。
    """
    entry = instanced_validate(spec)
    groups: dict = {}
    for item in entry["instances"]:
        key = (item["shape"], item["material"])
        group = groups.setdefault(key, {
            "shape": item["shape"], "material": item["material"],
            "transforms": []})
        group["transforms"].append({
            "position": item["position"], "rotation": item["rotation"],
            "scale": item["scale"]})
    grouped = list(groups.values())
    total = len(entry["instances"])
    return {"id": entry["id"], "groups": grouped,
            "instances": total, "draw_calls": len(grouped),
            "draw_calls_without_instancing": total}


def instanced_script() -> str:
    """🧊 計画からInstancedMeshを組み立てるスクリプトを返す。

    ``window.uiInstanced.build(THREE, plan, makeGeometry, makeMaterial)``
    がグループごとに1つの ``InstancedMesh`` を作り、配列を返す。
    形状と素材の実体は呼び出し側の工場関数が鍵から作る。行列は
    位置・回転・尺度から合成し、形状側のローカル座標は触らない。
    """
    return """(() => {
  const build = (THREE, plan, makeGeometry, makeMaterial) => {
    const matrix = new THREE.Matrix4();
    const position = new THREE.Vector3();
    const quaternion = new THREE.Quaternion();
    const euler = new THREE.Euler();
    const scale = new THREE.Vector3();
    return plan.groups.map(group => {
      const mesh = new THREE.InstancedMesh(
        makeGeometry(group.shape), makeMaterial(group.material),
        group.transforms.length);
      group.transforms.forEach((transform, index) => {
        position.fromArray(transform.position);
        euler.fromArray(transform.rotation);
        quaternion.setFromEuler(euler);
        scale.fromArray(transform.scale);
        matrix.compose(position, quaternion, scale);
        mesh.setMatrixAt(index, matrix);
      });
      mesh.instanceMatrix.needsUpdate = true;
      mesh.userData.uiInstanced = {shape: group.shape,
        material: group.material, count: group.transforms.length};
      return mesh;
    });
  };
  window.uiInstanced = {build};
})();"""
