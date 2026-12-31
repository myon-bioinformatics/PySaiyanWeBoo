"""🧊 ARワークスペース用オブジェクト状態モデル（stdlibのみ）。

共通部品の正本。組み立て側（3D工房等）はこの状態を描画・入力へ
結線するだけで、形状・配置・退避の二重管理を持たない。

原則（2026-12-31 ユーザー方針）:
- 形状（輪郭・頂点）はオブジェクト局所座標で不変に保持する。
- 位置・回転・拡縮（transform）と退避状態（stash）は形状と分離する。
  移動・回転・拡縮・退避・呼び戻しのどれでも元の形状は失われない。
- 手操作（掴む/動かす/回す/拡縮/置く/離す、画面外へ放って退避）と
  テキスト精密入力（位置・角度・等間隔）と音声の短い命令は、
  すべて同じ WorkspaceState への操作として表す（二重管理しない）。
- 退避は削除ではない。「戻ってきて」で同一オブジェクトが同じ
  transform のまま戻る。
- カメラ/マイク/音声認識はここでは扱わない（明示操作で起動する
  呼び出し側の責務。認識結果の文字列だけが parse_command に入る）。
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, replace

Vec3 = tuple[float, float, float]


def _vec3(value, name: str) -> Vec3:
    if isinstance(value, (str, bytes)) or len(value) != 3:
        raise ValueError(f"{name} must be a 3-sequence")
    out = []
    for component in value:
        if isinstance(component, bool) or not isinstance(component, (int, float)):
            raise ValueError(f"{name} components must be numbers")
        number = float(component)
        if not math.isfinite(number):
            raise ValueError(f"{name} components must be finite")
        out.append(number)
    return (out[0], out[1], out[2])


@dataclass(frozen=True)
class Shape:
    """オブジェクト局所座標の形状。生成後は不変。"""

    vertices: tuple[Vec3, ...]
    faces: tuple[tuple[int, int, int], ...] = ()

    def __post_init__(self):
        vertices = tuple(_vec3(v, "vertex") for v in self.vertices)
        if not vertices:
            raise ValueError("shape needs at least one vertex")
        faces = []
        for face in self.faces:
            if len(face) != 3:
                raise ValueError("face must be a triangle")
            tri = []
            for index in face:
                if isinstance(index, bool) or not isinstance(index, int):
                    raise ValueError("face indices must be ints")
                if not 0 <= index < len(vertices):
                    raise ValueError("face index out of range")
                tri.append(index)
            faces.append((tri[0], tri[1], tri[2]))
        object.__setattr__(self, "vertices", vertices)
        object.__setattr__(self, "faces", tuple(faces))


@dataclass(frozen=True)
class Transform:
    position: Vec3 = (0.0, 0.0, 0.0)
    rotation_deg: Vec3 = (0.0, 0.0, 0.0)  # XYZ Euler, degrees (text-input friendly)
    scale: Vec3 = (1.0, 1.0, 1.0)

    def __post_init__(self):
        object.__setattr__(self, "position", _vec3(self.position, "position"))
        object.__setattr__(self, "rotation_deg", _vec3(self.rotation_deg, "rotation_deg"))
        scale = _vec3(self.scale, "scale")
        if any(component == 0.0 for component in scale):
            raise ValueError("scale components must be non-zero")
        object.__setattr__(self, "scale", scale)


@dataclass(frozen=True)
class WorkspaceObject:
    object_id: str
    shape: Shape
    transform: Transform = field(default_factory=Transform)
    stashed: bool = False  # 画面外へ退避中。削除ではない。
    stashed_from: Transform | None = None  # 退避した時点の transform（呼び戻し先）

    def __post_init__(self):
        if not isinstance(self.object_id, str) or not self.object_id.strip():
            raise ValueError("object_id must be a non-empty string")


class WorkspaceState:
    """単一の正本状態。手・テキスト・音声はすべてここを更新する。"""

    def __init__(self, objects=()):
        self._objects: dict[str, WorkspaceObject] = {}
        self._stash_order: list[str] = []  # 最後に退避したものが末尾
        self._undo: list[tuple[dict, list]] = []
        self._redo: list[tuple[dict, list]] = []
        self._recording = False  # 初期投入は履歴にしない
        for obj in objects:
            self.add(obj)
        self._recording = True

    # --- Undo/Redo（形状は不変のまま、状態だけを巻き戻す） ---
    def _snapshot(self):
        return (dict(self._objects), list(self._stash_order))

    def _record(self) -> None:
        if not self._recording:
            return
        self._undo.append(self._snapshot())
        del self._undo[:-100]
        self._redo.clear()

    def undo(self) -> bool:
        if not self._undo:
            return False
        self._redo.append(self._snapshot())
        self._objects, self._stash_order = self._undo.pop()
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        self._undo.append(self._snapshot())
        self._objects, self._stash_order = self._redo.pop()
        return True

    def add(self, obj: WorkspaceObject) -> None:
        if obj.object_id in self._objects:
            raise ValueError(f"duplicate object_id: {obj.object_id}")
        self._record()
        self._objects[obj.object_id] = obj
        if obj.stashed:
            self._stash_order.append(obj.object_id)

    def get(self, object_id: str) -> WorkspaceObject:
        return self._objects[object_id]

    def visible(self) -> tuple[WorkspaceObject, ...]:
        return tuple(o for o in self._objects.values() if not o.stashed)

    def stashed(self) -> tuple[WorkspaceObject, ...]:
        return tuple(self._objects[i] for i in self._stash_order)

    # --- 手操作とテキスト入力が共有する操作（形状には触れない） ---
    def move(self, object_id: str, delta) -> WorkspaceObject:
        obj = self.get(object_id)
        d = _vec3(delta, "delta")
        pos = tuple(p + c for p, c in zip(obj.transform.position, d))
        return self._replace(obj, transform=replace(obj.transform, position=pos))

    def place(self, object_id: str, position) -> WorkspaceObject:
        obj = self.get(object_id)
        return self._replace(
            obj, transform=replace(obj.transform, position=_vec3(position, "position")))

    def rotate(self, object_id: str, rotation_deg) -> WorkspaceObject:
        obj = self.get(object_id)
        return self._replace(
            obj, transform=replace(obj.transform, rotation_deg=_vec3(rotation_deg, "rotation_deg")))

    def rescale(self, object_id: str, scale) -> WorkspaceObject:
        obj = self.get(object_id)
        return self._replace(obj, transform=replace(obj.transform, scale=_vec3(scale, "scale")))

    def stash(self, object_id: str) -> WorkspaceObject:
        """画面外へ放って退避。形状・transform はそのまま保持。"""
        obj = self.get(object_id)
        if obj.stashed:
            return obj
        self._stash_order.append(object_id)
        return self._replace(obj, stashed=True, stashed_from=obj.transform)

    def recall(self, object_id: str | None = None) -> WorkspaceObject | None:
        """「戻ってきて」: 指定が無ければ最後に退避した同一オブジェクトを戻す。"""
        if object_id is None:
            if not self._stash_order:
                return None
            object_id = self._stash_order[-1]
        obj = self.get(object_id)
        if not obj.stashed:
            return obj
        self._stash_order.remove(object_id)
        return self._replace(obj, stashed=False, stashed_from=None)

    def align(self, object_ids, *, axis: int = 0, start: float, end: float):
        """複数物体を軸方向に等間隔整列（他の座標・形状・退避状態は不変）。

        等間隔座標の数理は Aoi ``equal_spacing_positions`` と同一式だが、
        PSWBは単体配布のため依存を持ち込まずここで閉じる。退避中の
        物体は対象に含めない（呼び戻してから整列する）。
        """
        ids = list(object_ids)
        if axis not in (0, 1, 2):
            raise ValueError("axis must be 0, 1 or 2")
        if not ids:
            return ()
        objs = [self.get(i) for i in ids]
        if any(o.stashed for o in objs):
            raise ValueError("cannot align stashed objects; recall them first")
        lo, hi = _vec3((start, end, 0), "align range")[:2]
        if len(ids) == 1:
            positions = [(lo + hi) / 2.0]
        else:
            step = (hi - lo) / (len(ids) - 1)
            positions = [lo + step * i for i in range(len(ids))]
        self._record()  # 整列全体で履歴1件
        out = []
        for obj, value in zip(objs, positions):
            pos = list(obj.transform.position)
            pos[axis] = value
            out.append(self._replace(
                obj, _record=False,
                transform=replace(obj.transform, position=tuple(pos))))
        return tuple(out)

    def _replace(self, obj: WorkspaceObject, *, _record=True, **changes) -> WorkspaceObject:
        if _record:
            self._record()
        updated = replace(obj, **changes)
        assert updated.shape is obj.shape  # 形状は同一オブジェクトのまま
        self._objects[obj.object_id] = updated
        return updated

    # --- 保存・再読込（形状と状態を分けて直列化） ---
    def to_json(self) -> str:
        payload = {
            "objects": [
                {
                    "id": o.object_id,
                    "shape": {"vertices": o.shape.vertices, "faces": o.shape.faces},
                    "transform": {
                        "position": o.transform.position,
                        "rotation_deg": o.transform.rotation_deg,
                        "scale": o.transform.scale,
                    },
                    "stashed": o.stashed,
                    "stashed_from": (
                        None if o.stashed_from is None else {
                            "position": o.stashed_from.position,
                            "rotation_deg": o.stashed_from.rotation_deg,
                            "scale": o.stashed_from.scale,
                        }),
                }
                for o in self._objects.values()
            ],
            "stash_order": list(self._stash_order),
        }
        return json.dumps(payload, ensure_ascii=False)

    @classmethod
    def from_json(cls, text: str) -> "WorkspaceState":
        payload = json.loads(text)
        state = cls()
        for entry in payload["objects"]:
            state.add(WorkspaceObject(
                object_id=entry["id"],
                shape=Shape(
                    vertices=tuple(tuple(v) for v in entry["shape"]["vertices"]),
                    faces=tuple(tuple(f) for f in entry["shape"]["faces"]),
                ),
                transform=Transform(
                    position=tuple(entry["transform"]["position"]),
                    rotation_deg=tuple(entry["transform"]["rotation_deg"]),
                    scale=tuple(entry["transform"]["scale"]),
                ),
                stashed=bool(entry["stashed"]),
                stashed_from=(
                    None if not entry.get("stashed_from") else Transform(
                        position=tuple(entry["stashed_from"]["position"]),
                        rotation_deg=tuple(entry["stashed_from"]["rotation_deg"]),
                        scale=tuple(entry["stashed_from"]["scale"]),
                    )),
            ))
        # 退避順は保存値で復元（add の順序に依存しない）
        state._stash_order = [i for i in payload.get("stash_order", [])
                              if state._objects[i].stashed]
        return state


# --- テキスト/音声の短い命令 → 同じ状態への操作 ---
# 音声は認識確定文字列がここに入るだけ。マイク起動・自動送信の
# 有効化は呼び出し側（明示的な音声モードON）が担う。
_RECALL_PHRASES = {"戻ってきて", "戻って来て", "もどってきて", "recall", "come back"}


def parse_command(text: str, *, selected_id: str | None = None) -> tuple[str, tuple] | None:
    """短い命令を (操作名, 引数) に変換。未知の命令は None（推測しない）。"""
    normalized = " ".join(str(text).strip().rstrip("。．.!！").split())
    if not normalized:
        return None
    if normalized in _RECALL_PHRASES:
        return ("recall", (selected_id,))
    if normalized in {"undo", "元に戻す", "戻す"}:
        return ("undo", ())
    if normalized in {"redo", "やり直し", "やり直す"}:
        return ("redo", ())
    parts = normalized.split(" ")
    verb, args = parts[0], parts[1:]
    if verb in {"align", "整列"} and len(args) == 3 and args[0] in "xyz":
        try:
            lo, hi = float(args[1]), float(args[2])
        except ValueError:
            return None
        return ("align", ("xyz".index(args[0]), lo, hi))
    try:
        numbers = tuple(float(a) for a in args)
    except ValueError:
        return None
    if verb in {"stash", "退避"} and not args:
        return ("stash", (selected_id,))
    if verb in {"move", "移動"} and len(numbers) == 3:
        return ("move", (selected_id, numbers))
    if verb in {"place", "配置"} and len(numbers) == 3:
        return ("place", (selected_id, numbers))
    if verb in {"rotate", "回転"} and len(numbers) == 3:
        return ("rotate", (selected_id, numbers))
    if verb in {"scale", "拡縮"} and len(numbers) in (1, 3):
        scale = numbers * 3 if len(numbers) == 1 else numbers
        return ("rescale", (selected_id, scale))
    return None


def apply_command(state: WorkspaceState, text: str, *, selected_id: str | None = None):
    """テキスト入力→送信の検証経路。適用できなければ None を返し状態は不変。"""
    parsed = parse_command(text, selected_id=selected_id)
    if parsed is None:
        return None
    verb, args = parsed
    if verb == "recall":
        return state.recall(args[0])
    if verb in {"undo", "redo"}:
        return getattr(state, verb)()
    if verb == "align":
        axis, lo, hi = args
        return state.align(
            [o.object_id for o in state.visible()], axis=axis, start=lo, end=hi)
    if args[0] is None:
        return None  # 対象未選択では推測で動かさない
    return getattr(state, verb)(*args)


# --- Pointer Events（指・マウス）→ 同じ状態への操作 ---
# 組み立て側は Pointer Events を粗いジェスチャ名へ写すだけ。
# 座標変換・当たり判定は呼び出し側、状態遷移はここが正本。
# テキスト命令（apply_command）と同一の WorkspaceState 操作へ入る。
_POINTER_GESTURES = {
    "drag": "move",        # 掴んで動かす（delta）
    "place": "place",      # 置く（position）
    "rotate": "rotate",    # 回す（rotation_deg）
    "pinch": "rescale",    # 広げる/つまむ（scale）
    "fling-off": "stash",  # 画面外へ放って退避（削除ではない）
    "tap-stashed": "recall",  # 退避中表示への直接タップで呼び戻し
}


def apply_pointer(state: WorkspaceState, gesture: str, object_id: str,
                  value=None):
    """手操作を単一状態へ適用。未知ジェスチャは None で状態不変。

    音声非対応端末でも tap-stashed で退避物を直接戻せる。
    カメラ・マイクはここでも要求しない。
    """
    verb = _POINTER_GESTURES.get(gesture)
    if verb is None or object_id not in state._objects:
        return None
    if verb in {"stash", "recall"}:
        return getattr(state, verb)(object_id)
    if value is None:
        return None
    return getattr(state, verb)(object_id, value)
