from argparse import Namespace
from types import SimpleNamespace

import pytest

from simads.hfss import ports, workflow


def layout():
    return {
        "units": "mm",
        "shapes": [{"name": "copper", "kind": "polygon", "points": [[0, 0], [2, 0], [2, 1], [0, 1]]}],
        "ports": [
            {
                "name": name, "number": number, "x": 0, "y": 0.5,
                "metadata": {"hfss": {"type": "edge-gap", "primitive": "copper", "edge": 3}},
            }
            for number, name in enumerate(("InP", "InN", "OutA", "OutB"), 1)
        ],
        "metadata": {"hfss": {"differential_pairs": [{"name": "IN_DIFF", "positive": "InP", "negative": "InN"}]}},
    }


class FakeApp:
    def __init__(self, reference="L2:GND:plane"):
        self.port_list = []
        self.pairs = []
        self.modeler = SimpleNamespace(oeditor=SimpleNamespace(
            GetProperties=lambda *_: ["HFSS Type", "Reference"],
            GetPropertyValue=lambda _tab, _server, key: {"HFSS Type": "Gap", "Reference": reference}[key],
        ))

    def create_edge_port(self, primitive, edge, **kwargs):
        assert (primitive, edge) == ("copper", 3)
        name = ("InP", "InN", "OutA", "OutB")[len(self.port_list)]
        self.port_list.append(name)
        return SimpleNamespace(name=name)

    def set_differential_pair(self, positive, negative, **kwargs):
        self.pairs.append((positive, negative, kwargs["differential_mode"]))
        return True


def test_declared_ports_are_created_without_legacy_feeds(monkeypatch):
    monkeypatch.setattr(ports, "apply_aedt_edge_gap_port_template", lambda *_: {})
    args = Namespace(port_type="layout", reference_ground_layer="L2")
    app = FakeApp()
    names, plan = ports.create_ports(app, layout(), args)
    assert names == ["InP", "InN", "OutA", "OutB"]
    assert app.pairs == [("InP", "InN", "IN_DIFF")]
    assert plan["created_port_numbers"] == [1, 2, 3, 4]
    assert all(port["readback"]["Reference"] == "L2:GND:plane" for port in plan["ports"])

    with pytest.raises(RuntimeError, match="reference mismatch"):
        ports.create_ports(FakeApp(reference="L3:GND:plane"), layout(), args)


def test_declared_edge_is_validated_before_aedt():
    data = layout()
    data["ports"][0]["metadata"]["hfss"]["edge"] = 4
    with pytest.raises(ValueError, match="Invalid edge 4"):
        ports.resolve_layout_port_plan(data, Namespace())


def test_project_defaults_load_from_configuration(monkeypatch):
    monkeypatch.setattr(workflow, "load_project_data", lambda *_args, **_kwargs: {
        "stackup_config": "example_stackup.json",
        "frequency": {"start_ghz": 0.1},
        "hfss": {"port_type": "layout", "setup_args": {"points": 400, "adaptive_frequency_ghz": 40}},
    })
    monkeypatch.setattr("sys.argv", ["hfss", "--profile", "home", "--layout", "layout.json", "--out-dir", "out", "--points", "101"])
    args = workflow.parse_args()
    assert args.port_type == "layout"
    assert args.route == "custom"
    assert args.stackup_config == workflow.REPO_ROOT / "example_stackup.json"
    assert (args.start_ghz, args.adaptive_frequency_ghz, args.points) == (0.1, 40, 101)
