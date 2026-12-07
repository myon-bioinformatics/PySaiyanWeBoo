"""Plain formula data shares the native MathML validation and output contract."""
import unittest
from xml.etree import ElementTree as ET

from pswlib import mathml as m


class FormulaInputTests(unittest.TestCase):
    def test_scalars_and_operations_match_native_constructors(self):
        cases = (
            ("α", m.math("α")),
            (12, m.math(12)),
            (-2.5, m.math(-2.5)),
            ({"frac": [{"sub": ["x", 1]}, 2]}, m.math(m.mfrac(m.msub("x", 1), 2))),
            ({"sup": ("x", 2)}, m.math(m.msup("x", 2))),
            ({"root": [8, 3]}, m.math(m.mroot(8, 3))),
            ({"under": [{"op": "∑"}, "i"]}, m.math(m.munder(m.mo("∑"), "i"))),
            ({"over": ["x", {"op": "¯"}]}, m.math(m.mover("x", m.mo("¯")))),
            ({"subsup": ["x", 1, 2]}, m.math(m.msubsup("x", 1, 2))),
            ({"underover": [{"op": "∑"}, 1, 3]}, m.math(m.munderover(m.mo("∑"), 1, 3))),
            ({"sqrt": {"row": ["x", {"op": "+"}, 1]}},
             m.math(m.msqrt(m.mrow("x", m.mo("+"), 1)))),
            ({"row": ("x", {"op": "="}, {"text": "入力値"})},
             m.math(m.mrow("x", m.mo("="), m.mtext("入力値")))),
            ({"text": 2.5}, m.math(m.mtext(2.5))),
        )
        for spec, expected in cases:
            with self.subTest(spec=spec):
                self.assertEqual(m.formula(spec), expected)
                self.assertEqual(m.mathml_fence_html(m.formula(spec)), expected)

    def test_matrix_preserves_cell_order_and_nested_expressions(self):
        rows = ((1, {"sub": ["x", 2]}), ({"frac": [3, 4]}, "α"))
        result = m.formula({"matrix": rows})
        self.assertEqual(result, m.math(m.matrix([
            [1, m.msub("x", 2)], [m.mfrac(3, 4), "α"],
        ])))
        ns = {"m": "http://www.w3.org/1998/Math/MathML"}
        root = ET.fromstring(result)
        self.assertEqual([
            ["".join(cell.itertext()) for cell in row]
            for row in root.findall("m:mtable/m:mtr", ns)
        ], [["1", "x2"], ["34", "α"]])
        self.assertEqual(m.formula({"matrix": [[1]]}), m.math(m.matrix([[1]])))

    def test_strings_are_escaped_text_and_operators_are_explicit(self):
        source = '<script onclick="bad()">x</script>&'
        result = m.formula({"row": [source, {"op": "<"}, {"text": source}]})
        self.assertNotIn("<script", result)
        self.assertNotIn("<mi onclick", result)
        root = ET.fromstring(result)
        self.assertEqual([child.text for child in root[0]], [source, "<", source])
        self.assertEqual([child.tag.rsplit("}", 1)[-1] for child in root[0]],
                         ["mi", "mo", "mtext"])

    def test_invalid_values_and_shapes_are_rejected(self):
        cases = (
            None, True, False, [], (), {}, object(), m.mi("x"), "", "  ",
            {"unknown": 1}, {"frac": [1, 2], "style": "display:none"},
            {1: "x"}, {("frac",): [1, 2]},
            {"row": []}, {"row": "x"}, {"sqrt": [1]},
            {"op": ["+"]}, {"text": {"row": ["x"]}},
            {"matrix": []}, {"matrix": [1]}, {"matrix": [[]]},
            {"matrix": [[1, 2], [3]]}, {"matrix": [[1], "x"]},
            {"matrix": [[True]]}, {"matrix": [[None]]},
        )
        for spec in cases:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                m.formula(spec)
        for name, count in (("frac", 2), ("sub", 2), ("sup", 2), ("root", 2),
                            ("under", 2), ("over", 2), ("subsup", 3), ("underover", 3)):
            for arguments in ([1] * (count - 1), [1] * (count + 1), "x", None):
                with self.subTest(operation=name, arguments=arguments), self.assertRaises(ValueError):
                    m.formula({name: arguments})

    def test_boolean_null_and_nonfinite_tokens_are_rejected_at_every_entry(self):
        for value in (True, False, None, float("nan"), float("inf"), -float("inf")):
            for spec in (value, {"op": value}, {"text": value}, {"sqrt": value},
                         {"frac": [value, 2]}, {"matrix": [[value]]}):
                with self.subTest(spec=spec), self.assertRaises(ValueError):
                    m.formula(spec)

    def test_depth_boundary_includes_the_math_root_and_matrix_structure(self):
        spec = "x"
        for _ in range(23):
            spec = {"sqrt": spec}
        self.assertIn("<mi>x</mi>", m.formula(spec))
        with self.assertRaisesRegex(ValueError, "structural limit"):
            m.formula({"sqrt": spec})

        spec = {"matrix": [[1]]}
        for _ in range(20):
            spec = {"sqrt": spec}
        self.assertIn("<mtd><mn>1</mn></mtd>", m.formula(spec))
        with self.assertRaisesRegex(ValueError, "structural limit"):
            m.formula({"sqrt": spec})

    def test_node_boundary_counts_expanded_matrix_nodes(self):
        self.assertEqual(m.formula({"row": [1] * 254}).count("<mn>"), 254)
        with self.assertRaisesRegex(ValueError, "structural limit"):
            m.formula({"row": [1] * 255})

        cells = [1] * 126
        cells[0] = {"sqrt": 1}
        self.assertEqual(len(list(ET.fromstring(m.formula({"matrix": [cells]})).iter())), 256)
        cells[1] = {"sqrt": 1}
        with self.assertRaisesRegex(ValueError, "structural limit"):
            m.formula({"matrix": [cells]})
        with self.assertRaisesRegex(ValueError, "structural limit"):
            m.formula({"matrix": [[1] * 127]})

    def test_cycles_stop_with_the_structural_error(self):
        direct = {}
        direct["sqrt"] = direct
        children = []
        row = {"row": children}
        children.append(row)
        matrix_rows = [[]]
        matrix = {"matrix": matrix_rows}
        matrix_rows[0].append(matrix)
        for spec in (direct, row, matrix):
            with self.assertRaisesRegex(ValueError, "structural limit"):
                m.formula(spec)

    def test_output_size_and_xml_characters_use_the_existing_contract(self):
        overhead = len(m.formula({"text": "x"}).encode("utf-8")) - 1
        text = "x" * (16384 - overhead)
        self.assertEqual(len(m.formula({"text": text}).encode("utf-8")), 16384)
        for value in (text + "x", "あ" * 5462, "\x00", "\ud800"):
            with self.subTest(value=value[:20]), self.assertRaises(ValueError):
                m.formula({"text": value})
