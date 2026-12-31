"""🧊 Object state: shape stays local and immutable; transform/stash move."""
import unittest

from pswlib.object_state import (
    Shape, Transform, WorkspaceObject, WorkspaceState, apply_command, parse_command,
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


if __name__ == "__main__":
    unittest.main()
