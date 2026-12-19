import unittest

import shapely as sh

from tools.workflows.run_allegro_gnd import CORE, boundary, drc_review, five_layer_stack, read_csv


class GroundWorkflowTests(unittest.TestCase):
    def test_envelopes_preserve_margin(self):
        trace = sh.LineString([(0, 0), (0, 50), (40, 50)]).buffer(.12)
        rect = boundary(trace, "rect", 10)
        conformal = boundary(trace, "conformal", 10)
        self.assertLess(conformal.area, rect.area)
        for outline in (rect, conformal):
            self.assertTrue(outline.contains(trace))
            self.assertGreaterEqual(outline.boundary.distance(trace), 10)

    def test_split_islands_rejected(self):
        points = sh.MultiPoint([(0, 0), (100, 0)])
        with self.assertRaisesRegex(ValueError, "Disconnected"):
            boundary(points, "conformal", 2)

    def test_drc_keeps_net_and_multiplicity(self):
        row = 'neck|TOP|(1 2)|9.72|9|"line" "A" nil nil ((0 0) (1 1))'
        reversed_row = row.replace("(0 0) (1 1)", "(1 1) (0 0)")
        changed = row.replace('"A"', '"B"')
        result = drc_review([reversed_row, row, changed], [row])
        self.assertEqual(result["inherited"], 1)
        self.assertEqual(result["new"], [row, changed])

    def test_five_layer_stack(self):
        original = read_csv(CORE/"stackup.csv")
        stack = five_layer_stack(original)
        self.assertEqual([r["name"] for r in stack[::2]],
                         ["TOP", "L2_GND", "L3_GND", "L4_ART", "BOTTOM"])
        self.assertEqual(sum(float(r["thickness_um"]) for r in stack), 1037)
        self.assertEqual(stack[-2]["thickness_um"], "408.000000")
        self.assertEqual(original[8]["name"], "L5_GND")
        with self.assertRaises(ValueError):
            five_layer_stack(stack)
