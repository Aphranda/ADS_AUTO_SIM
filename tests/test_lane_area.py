import unittest

from tools.layout.audit_lane_area import audit


def box(x):
    return [[x, 0], [x+2, 0], [x+2, 1], [x, 1]]


def trace(net, x):
    return dict(kind="polygon", metadata=dict(net=net, copper_layer="TOP"), points=box(x))


class AreaTests(unittest.TestCase):
    def setUp(self):
        self.base = dict(units="mm", signal_layer="TOP",
                         segments=[dict(net="A", baseline_outline=box(0))])
        self.layout = dict(units="mm", metadata=dict(signal_layer="TOP"), shapes=[])

    def test_same_area_shift_and_duplicate(self):
        self.layout["shapes"] = [trace("A", 1)] * 2
        result = audit(self.base, self.layout, 0.9)
        self.assertFalse(result["passed"])
        self.assertAlmostEqual(result["totals"]["iou"], 1/3)
        self.assertEqual(result["totals"]["missing_mm2"], 1)
        self.assertEqual(result["totals"]["extra_mm2"], 1)

    def test_triple_overlap_counted_once(self):
        self.layout["shapes"] = [trace(n, 0) for n in "ABC"]
        result = audit(self.base, self.layout)
        self.assertEqual(len(result["conflicts"]), 3)
        self.assertEqual(result["overlap_mm2"], 2)
        self.assertFalse(result["passed"])

    def test_missing_and_exact(self):
        self.assertFalse(audit(self.base, self.layout)["passed"])
        self.layout["shapes"] = [trace("A", 0)]
        self.assertTrue(audit(self.base, self.layout, 1)["passed"])

    def test_neck_between_wider_runs(self):
        outline = [[0, 0], [0.8, 0], [0.8, 0.2], [1.2, 0.2], [1.2, 0], [2, 0],
                   [2, 1], [1.2, 1], [1.2, 0.8], [0.8, 0.8], [0.8, 1], [0, 1]]
        seg = self.base["segments"][0]
        seg.update(centerline=[[0, 0.5], [2, 0.5]], width_mm=1, baseline_outline=outline)
        self.layout["shapes"] = [trace("A", 0)]
        neck, = audit(self.base, self.layout)["necks"]["candidates"]
        self.assertAlmostEqual(neck["length_mm"], 0.4)
        self.assertAlmostEqual(neck["snapshot_mm"], 0.6)
        self.assertEqual(neck["status"], "overwide")
        self.layout["shapes"][0]["points"] = outline
        self.assertEqual(audit(self.base, self.layout)["necks"]["candidates"][0]["status"], "matched")

    def test_round_caps_are_not_necks(self):
        from shapely import LineString
        line = [[0, 0], [2, 0]]
        outline = list(LineString(line).buffer(0.1).exterior.coords)
        self.base["segments"][0].update(centerline=line, width_mm=0.2, baseline_outline=outline)
        self.assertFalse(audit(self.base, self.layout)["necks"]["candidates"])
