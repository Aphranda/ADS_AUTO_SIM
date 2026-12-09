import importlib.util
import math
from pathlib import Path

import pytest


_TOOL = Path(__file__).resolve().parents[1] / "tools/layout/generate_diff_cpwg_layout.py"
_SPEC = importlib.util.spec_from_file_location("generate_diff_cpwg_layout", _TOOL)
generator = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(generator)


def test_staggered_fence_matches_both_variants_and_preserves_row_one():
    params = {"via_row_spacing": 0.80}
    single_straight = generator.build({}, taper=False)
    single_taper = generator.build({}, taper=True)
    straight = generator.build(params, taper=False)
    taper = generator.build(params, taper=True)
    assert straight["ports"] == taper["ports"] == single_straight["ports"] == single_taper["ports"]
    signal_geometry = lambda layout: [s for s in layout["shapes"] if s.get("name") in
                                      ("trace_p", "trace_n", "pad_p", "pad_n")]
    assert signal_geometry(straight) == signal_geometry(single_straight)
    assert signal_geometry(taper) == signal_geometry(single_taper)

    def vias(layout):
        return {shape["name"]: (shape["x"], shape["y"])
                for shape in layout["shapes"] if shape["kind"] == "via"}

    centers = vias(straight)
    assert centers == vias(taper)
    meta = straight["metadata"]
    fence = next(feature for feature in meta["features"] if feature["type"] == "ground_via_fence")
    paths = {name: [centers[via] for via in names] for name, names in fence["paths"].items()}
    feed = meta["params"]["l_diff"]
    bridge = paths["inner_bridge_row2"]
    assert bridge[0] == paths["inner_p_row2"][0]
    assert bridge[-1] == paths["inner_n_row2"][0]
    assert all(0.75 <= math.dist(a, b) <= meta["geometry_rules"]["via_fence_max_step_mm"]
               for a, b in zip(bridge, bridge[1:]))
    fork_fill = paths["inner_fork_fill"]
    assert len(fork_fill) == 3
    assert fork_fill[0][1] == pytest.approx(0.75)
    assert fork_fill[1][1] == 0.0
    assert fork_fill[2][1] == pytest.approx(-0.75)
    assert fork_fill[0][0] == fork_fill[1][0] == fork_fill[2][0]
    assert fork_fill[1][0] < bridge[1][0]
    assert paths["inner_fork_link"] == [fork_fill[1], bridge[1]]
    assert all(math.dist(a, b) == pytest.approx(0.75, abs=0.001)
               for a, b in zip(fork_fill, fork_fill[1:]))
    assert len(centers) == 241

    # Compare row 2 against actual row 1 stations, not the nominal pitch.
    first = [(x, y) for x, y in paths["outer_p"] if x <= feed]
    second = paths["outer_p_row2"]
    assert len(first) > 2
    for (x1, y1), (x2, _), (x, y) in zip(first, first[1:], second):
        assert x == pytest.approx((x1 + x2) / 2, abs=0.0001)
        assert y - y1 == pytest.approx(params["via_row_spacing"], abs=0.0001)

    for tag, sign in (("p", 1), ("n", -1)):
        first_wrap = paths[f"launch_{tag}"]
        second_wrap = paths[f"launch_{tag}_row2"]
        assert second_wrap[0] == paths[f"inner_{tag}_row2"][-1]
        assert second_wrap[-1] == paths[f"outer_{tag}_row2"][-1]
        assert not set(first_wrap) & set(second_wrap)
        center = (meta["x_pad_mm"], sign * meta["params"]["pitch"] / 2)

        def angle(via):
            return math.atan2(via[1] - center[1], via[0] - center[0])

        angles = [angle(via) for via in first_wrap]
        for via in second_wrap:
            assert min(abs(math.remainder(angle(via) - a, math.tau)) for a in angles) > 0.10
    assert meta["geometry_validation"]["status"] == "passed"
    assert taper["metadata"]["geometry_validation"]["status"] == "passed"
