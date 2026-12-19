from types import SimpleNamespace as Obj

import unittest

from tools.layout.extract_vias_parametric import extract
from tools.layout.param_model_lane import layer_vias, check_via_contacts


def instance(pin=False):
    pad = Obj(shape="circle", parameters_values=[0.0004])
    ps = Obj(hole_diameter=0.0002, pad_by_layer={"TOP": pad})
    return Obj(net_name="A", position=[0.001, 0.002], padstack_definition="via",
               padstack_def=ps, start_layer="TOP", stop_layer="L2", is_pin=pin,
               backdrill_top=False, backdrill_bottom=False, backdrill_type="no_drill",
               backdrill_layer="", backdrill_diameter=0, backdrill_offset=0)


class TestLaneVias(unittest.TestCase):
    def test_blind_via_and_pin(self):
        data = extract({1: instance(), 2: instance(True)})
        assert (data["instance_count"], data["count"]) == (2, 1)
        data["signal_layers"] = ["TOP", "L2", "L3"]
        assert not layer_vias(data, "L3", {"A"})
        assert not layer_vias(data, "TOP", {"B"})
        vias = layer_vias(data, "TOP", {"A"})
        assert vias[0]["drill_mm"] == 0.2
        shapes = [{"kind": "polygon", "metadata": {"net": "A"},
                   "points": [[1.3, 1], [2, 1], [2, 3], [1.3, 3]]}]
        check_via_contacts(vias, shapes)
        assert vias[0]["trace_gap_mm"] == 0.1
        vias[0]["x_mm"] = 1.2
        check_via_contacts(vias, shapes)
        assert vias[0]["trace_gap_mm"] == 0

    def test_failed_extraction_is_visible(self):
        with self.assertRaisesRegex(RuntimeError, "instance 42"):
            extract({42: Obj(net_name="A")})
        with self.assertRaisesRegex(ValueError, "No matching"):
            extract({42: instance()}, {"B"})
