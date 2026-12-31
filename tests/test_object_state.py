"""🧊 Object state: shape stays local and immutable; transform/stash move."""
import unittest

from pswlib.object_state import (
    Shape, Transform, WorkspaceObject, WorkspaceState, apply_command, apply_pointer, parse_command,
)

CUBE = Shape(
    vertices=tuple((x, y, z) for z in (0, 1) for y in (0, 1) for x in (0, 1)),
    faces=((0, 1, 2), (4, 6, 5)),
)


def make_state():
    return WorkspaceState([
        WorkspaceObject("cube", CUBE, Transform(position=(1, 2, 3))),
        WorkspaceObject("sheet", Shape(vertices=((0, 0, 0), (1, 0, 0), (0, 1, 0)))),
    ])


class ObjectStateTests(unittest.TestCase):
    def test_move_rotate_scale_keep_original_shape(self):
        state = make_state()
        before = state.get("cube").shape
        state.move("cube", (3, -2, 5))
        state.rotate("cube", (0, 45, 0))
        state.rescale("cube", (2, 2, 2))
        obj = state.get("cube")
        self.assertIs(obj.shape, before)
        self.assertEqual(obj.shape.vertices, CUBE.vertices)
        self.assertEqual(obj.transform.position, (4.0, 0.0, 8.0))
        self.assertEqual(obj.transform.rotation_deg, (0.0, 45.0, 0.0))

    def test_stash_is_not_deletion_and_recall_restores_same_object(self):
        state = make_state()
        state.stash("cube")
        self.assertEqual([o.object_id for o in state.visible()], ["sheet"])
        recalled = apply_command(state, "戻ってきて")
        self.assertEqual(recalled.object_id, "cube")
        self.assertFalse(recalled.stashed)
        self.assertEqual(recalled.transform.position, (1.0, 2.0, 3.0))
        self.assertIs(recalled.shape, CUBE)

    def test_recall_order_is_last_stashed_first(self):
        state = make_state()
        state.stash("cube")
        state.stash("sheet")
        self.assertEqual(state.recall().object_id, "sheet")
        self.assertEqual(state.recall().object_id, "cube")
        self.assertIsNone(state.recall())

    def test_text_and_hand_ops_share_one_state(self):
        state = make_state()
        state.move("cube", (1, 0, 0))  # 手操作相当
        apply_command(state, "place 10 20 30", selected_id="cube")  # テキスト精密入力
        self.assertEqual(state.get("cube").transform.position, (10.0, 20.0, 30.0))
        apply_command(state, "scale 2", selected_id="cube")
        self.assertEqual(state.get("cube").transform.scale, (2.0, 2.0, 2.0))

    def test_unknown_or_unselected_command_leaves_state_unchanged(self):
        state = make_state()
        self.assertIsNone(parse_command("何かして"))
        self.assertIsNone(apply_command(state, "move 1 2 3"))  # 対象未選択
        self.assertEqual(state.get("cube").transform.position, (1.0, 2.0, 3.0))

    def test_save_reload_round_trip_including_stash(self):
        state = make_state()
        state.move("cube", (1, 1, 1))
        state.stash("sheet")
        restored = WorkspaceState.from_json(state.to_json())
        self.assertEqual(restored.get("cube").transform.position, (2.0, 3.0, 4.0))
        self.assertEqual(restored.get("cube").shape.vertices, CUBE.vertices)
        self.assertEqual([o.object_id for o in restored.stashed()], ["sheet"])
        self.assertEqual(restored.recall().object_id, "sheet")

    def test_invalid_inputs_raise(self):
        with self.assertRaises(ValueError):
            Shape(vertices=())
        with self.assertRaises(ValueError):
            Shape(vertices=((0, 0, 0),), faces=((0, 0, 5),))
        with self.assertRaises(ValueError):
            Transform(scale=(0, 1, 1))
        with self.assertRaises(ValueError):
            make_state().move("cube", (float("nan"), 0, 0))


class UndoRedoAlignTests(unittest.TestCase):
    def test_undo_redo_share_hand_and_text_ops(self):
        state = make_state()
        self.assertFalse(state.undo())  # 初期投入は履歴にしない
        state.move("cube", (1, 0, 0))
        apply_command(state, "place 10 20 30", selected_id="cube")
        self.assertTrue(apply_command(state, "元に戻す"))
        self.assertEqual(state.get("cube").transform.position, (2.0, 2.0, 3.0))
        self.assertTrue(apply_command(state, "redo"))
        self.assertEqual(state.get("cube").transform.position, (10.0, 20.0, 30.0))
        state.undo()
        state.move("cube", (0, 1, 0))  # 新規操作でredoは消える
        self.assertFalse(state.redo())
        self.assertIs(state.get("cube").shape, CUBE)

    def test_undo_restores_stash_and_recall(self):
        state = make_state()
        state.stash("cube")
        self.assertEqual(state.get("cube").stashed_from.position, (1.0, 2.0, 3.0))
        state.undo()
        self.assertFalse(state.get("cube").stashed)
        self.assertIsNone(state.get("cube").stashed_from)
        state.redo()
        recalled = apply_command(state, "戻ってきて")
        self.assertFalse(recalled.stashed)
        self.assertIsNone(recalled.stashed_from)

    def test_align_equal_spacing_visible_only_one_history_entry(self):
        state = make_state()
        state.add(WorkspaceObject("ball", Shape(vertices=((0, 0, 0),))))
        aligned = apply_command(state, "整列 x 0 10")
        self.assertEqual([o.transform.position[0] for o in aligned],
                         [0.0, 5.0, 10.0])
        self.assertEqual(state.get("cube").transform.position[1:], (2.0, 3.0))
        state.undo()  # 整列全体が1件
        self.assertEqual(state.get("cube").transform.position, (1.0, 2.0, 3.0))
        state.stash("sheet")
        with self.assertRaises(ValueError):
            state.align(["cube", "sheet"], axis=0, start=0, end=1)
        # テキスト整列は退避中を除く可視物体だけが対象
        aligned = apply_command(state, "align y 0 4")
        self.assertEqual([o.object_id for o in aligned], ["cube", "ball"])

    def test_stashed_from_round_trip_and_old_payload(self):
        state = make_state()
        state.stash("cube")
        restored = WorkspaceState.from_json(state.to_json())
        self.assertEqual(restored.get("cube").stashed_from.position, (1.0, 2.0, 3.0))
        import json
        payload = json.loads(state.to_json())
        for entry in payload["objects"]:
            entry.pop("stashed_from", None)  # 旧保存形式
        legacy = WorkspaceState.from_json(json.dumps(payload))
        self.assertTrue(legacy.get("cube").stashed)
        self.assertIsNone(legacy.get("cube").stashed_from)


if __name__ == "__main__":
    unittest.main()


class PointerDispatchTests(unittest.TestCase):
    """#891: Pointer Events と文字命令が同一状態へ入る統合面。"""

    def test_pointer_and_text_share_one_state_and_history(self):
        state = make_state()
        apply_pointer(state, "drag", "cube", (1, 0, 0))
        self.assertEqual(state.get("cube").transform.position, (2.0, 2.0, 3.0))
        apply_command(state, "place 5 5 5", selected_id="cube")
        self.assertEqual(state.get("cube").transform.position, (5.0, 5.0, 5.0))
        self.assertTrue(state.undo())  # 文字操作を戻す
        self.assertEqual(state.get("cube").transform.position, (2.0, 2.0, 3.0))
        self.assertTrue(state.undo())  # 手操作も同じ履歴
        self.assertEqual(state.get("cube").transform.position, (1.0, 2.0, 3.0))
        self.assertIs(state.get("cube").shape, CUBE)

    def test_fling_off_stashes_and_direct_tap_recalls_same_object(self):
        state = make_state()
        apply_pointer(state, "fling-off", "cube")
        self.assertTrue(state.get("cube").stashed)
        reloaded = WorkspaceState.from_json(state.to_json())
        self.assertTrue(reloaded.get("cube").stashed)
        # 音声非対応でも直接タップで同一物体が戻る
        recalled = apply_pointer(reloaded, "tap-stashed", "cube")
        self.assertFalse(recalled.stashed)
        self.assertEqual(recalled.transform.position, (1.0, 2.0, 3.0))
        self.assertEqual(recalled.shape.vertices, CUBE.vertices)

    def test_unknown_gesture_or_object_leaves_state_unchanged(self):
        state = make_state()
        before = state.to_json()
        self.assertIsNone(apply_pointer(state, "teleport", "cube", (9, 9, 9)))
        self.assertIsNone(apply_pointer(state, "drag", "missing", (1, 0, 0)))
        self.assertIsNone(apply_pointer(state, "drag", "cube"))
        self.assertEqual(state.to_json(), before)
        self.assertFalse(state.undo())  # 履歴も増えていない

    def test_state_and_dial_modules_request_no_camera_or_mic(self):
        # 受け入れ条件: 初期化時にカメラ・マイク権限を要求しない。
        # 状態/ダイヤル正本はデバイスAPI参照自体を持たない。
        import pathlib
        root = pathlib.Path(__file__).resolve().parent.parent / "pswlib"
        for name in ("object_state.py", "rotary_dial.py"):
            source = (root / name).read_text(encoding="utf-8")
            for token in ("getUserMedia", "mediaDevices", "SpeechRecognition",
                          "MediaRecorder"):
                self.assertNotIn(token, source, f"{name}: {token}")
