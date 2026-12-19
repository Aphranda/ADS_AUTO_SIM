import unittest
import math

from tools.layout.allegro_routes import centerline, convert, width_changes


class TestAllegroRoutes(unittest.TestCase):
    def test_native_width_break(self):
        template = dict(signal_layer="TOP", layout_id="sample", reference_layers=[],
                        segments=[dict(net="A", pair="1", side="P")])
        lines = ["S!mils!ETCH!TOP!A!123 1!LINE!257!0!0!10!0!7.20!!!!!CONNECT!",
                 "S!mils!ETCH!TOP!A!123 2!ARC!256!10!0!20!10!10!10!10!7.54!COUNTERCLOCKWISE!CONNECT!"]
        runs = convert(lines[::-1], template)["segments"]
        change, = width_changes(runs)
        self.assertEqual(change["xy_mm"], [0.254, 0])
        self.assertEqual((change["from_mm"], change["to_mm"]), (0.18288, 0.191516))
        arc = centerline(runs[1]["start_mm"], runs[1]["route"])
        self.assertEqual(arc[-1], [0.508, 0.254])
        self.assertLess(len(arc), 30)
        for p in arc:
            self.assertAlmostEqual(math.dist(p, [0.254, 0.254]), 0.254)
        runs[1]["start_mm"] = [1, 1]
        with self.assertRaises(ValueError):
            width_changes(runs)

    def test_clockwise_arc(self):
        points = centerline([0, 1], [dict(end_mm=[1, 0], radius_mm=1,
                                         center_mm=[0, 0], clockwise=True)])
        self.assertTrue(all(x >= 0 and y >= 0 for x, y in points))
        self.assertGreater(len(points), 2)
