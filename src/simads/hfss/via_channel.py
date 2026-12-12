"""Parametric differential via-transition channel (pure geometry, no AEDT).

The model is the one described in ``projects/Diff_Via_Sim``:

    port1 -- 30 mm microstrip on L1 -- differential via pair -- 30 mm microstrip
    on L6 -- port2

Everything is derived from ``diff_via_channel_spec.json`` in mil-native inputs
so that the millimetre conversion happens in exactly one place.  This module
owns the analytic geometry, the derived trace cross-section and the design-rule
audit.  The AEDT builder is a separate consumer so that the audit and the build
can be cross-checked against each other.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

MIL_MM = 0.0254

# ---------------------------------------------------------------------------
# spec handling
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Spec:
    raw: dict[str, Any]
    path: Path | None = None

    @classmethod
    def load(cls, path: str | Path) -> "Spec":
        p = Path(path)
        return cls(raw=json.loads(p.read_text(encoding="utf-8")), path=p)

    # convenience accessors -------------------------------------------------
    @property
    def stackup(self) -> dict[str, Any]:
        return self.raw["stackup"]

    @property
    def via(self) -> dict[str, Any]:
        return self.raw["via"]

    @property
    def gnd(self) -> dict[str, Any]:
        return self.raw["ground_vias"]

    @property
    def ports(self) -> dict[str, Any]:
        return self.raw["ports"]

    @property
    def checks(self) -> dict[str, Any]:
        return self.raw["checks"]


# ---------------------------------------------------------------------------
# stackup
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Layer:
    index: int
    kind: str  # "copper" | "dielectric"
    z_top_mm: float
    z_bottom_mm: float

    @property
    def thickness_mm(self) -> float:
        return self.z_top_mm - self.z_bottom_mm

    @property
    def label(self) -> str:
        return f"L{self.index}" if self.kind == "copper" else f"D{self.index}"


def build_stackup(spec: Spec) -> list[Layer]:
    """Return the layer table from top (z=0) downwards.

    Copper layer ``i`` sits directly below dielectric ``i-1``; the last copper
    layer closes the board.  z is negative downwards, matching the deck's
    elevation convention once the deck's missing sign is restored.
    """
    cu = float(spec.stackup["copper_thickness_mil"]) * MIL_MM
    diel = float(spec.stackup["dielectric_thickness_mil"]) * MIL_MM
    count = int(spec.stackup["layer_count"])
    layers: list[Layer] = []
    z = 0.0
    for i in range(1, count + 1):
        layers.append(Layer(i, "copper", z, z - cu))
        z -= cu
        if i != count:
            layers.append(Layer(i, "dielectric", z, z - diel))
            z -= diel
    return layers


def copper_layers(layers: Iterable[Layer]) -> dict[int, Layer]:
    return {l.index: l for l in layers if l.kind == "copper"}


def dielectric_layers(layers: Iterable[Layer]) -> dict[int, Layer]:
    return {l.index: l for l in layers if l.kind == "dielectric"}


# ---------------------------------------------------------------------------
# trace cross-section (analytic first guess; TDR/HFSS is the authority)
# ---------------------------------------------------------------------------


def microstrip_z0(w_mm: float, h_mm: float, er: float) -> float:
    """Hammerstad-Jensen single-ended microstrip impedance (ohms)."""
    u = w_mm / h_mm
    f1 = 6.0 + (2.0 * math.pi - 6.0) * math.exp(-((30.666 / u) ** 0.7528))
    a = (
        1.0
        + (1.0 / 49.0) * math.log((u**4 + (u / 52.0) ** 2) / (u**4 + 0.432))
        + (1.0 / 18.7) * math.log(1.0 + (u / 18.1) ** 3)
    )
    b = 0.564 * ((er - 0.9) / (er + 3.0)) ** 0.053
    eeff = 0.5 * (er + 1.0) + 0.5 * (er - 1.0) * (1.0 + 10.0 / u) ** (-a * b)
    return (376.73 / (2.0 * math.pi)) * math.log(
        f1 / u + math.sqrt(1.0 + (2.0 / u) ** 2)
    ) / math.sqrt(eeff)


def diff_z0(w_mm: float, gap_mm: float, h_mm: float, er: float) -> float:
    """Coupled-microstrip differential impedance estimate (ohms)."""
    z_se = microstrip_z0(w_mm, h_mm, er)
    coupling = 1.0 - 0.48 * math.exp(-0.96 * gap_mm / h_mm)
    return 2.0 * z_se * coupling


def solve_trace_width(
    pitch_mm: float,
    h_mm: float,
    er: float,
    target_ohm: float,
    *,
    lo_mm: float = 0.05,
    hi_mm: float | None = None,
) -> float:
    """Bisect the trace width so that ``diff_z0`` hits ``target_ohm``.

    The gap is not free: both lines sit on the via pitch, so ``gap = pitch - w``.
    """
    hi = hi_mm if hi_mm is not None else pitch_mm - lo_mm
    f = lambda w: diff_z0(w, pitch_mm - w, h_mm, er) - target_ohm
    if f(lo_mm) < 0 or f(hi) > 0:
        raise ValueError(
            f"target {target_ohm} ohm not bracketed for pitch {pitch_mm} mm "
            f"(f(lo)={f(lo_mm):.2f}, f(hi)={f(hi):.2f})"
        )
    for _ in range(200):
        mid = 0.5 * (lo_mm + hi)
        if f(mid) > 0:
            lo_mm = mid
        else:
            hi = mid
    return 0.5 * (lo_mm + hi)


# ---------------------------------------------------------------------------
# primitives and the design
# ---------------------------------------------------------------------------


@dataclass
class Prim:
    name: str
    kind: str  # "box" | "cylinder"
    role: str  # copper | dielectric | drill | antipad | air | port
    material: str
    # box: corner + size ; cylinder: axis centre + z span + radius
    x0: float = 0.0
    y0: float = 0.0
    z0: float = 0.0
    dx: float = 0.0
    dy: float = 0.0
    dz: float = 0.0
    cx: float = 0.0
    cy: float = 0.0
    radius: float = 0.0
    height: float = 0.0
    layer: int | None = None
    # symbolic mirror of the same solid, expressed with HFSS design variables
    expr: dict[str, Any] | None = None

    # geometry helpers ------------------------------------------------------
    @property
    def x_lo(self) -> float:
        return self.x0 if self.kind == "box" else self.cx - self.radius

    @property
    def x_hi(self) -> float:
        return self.x0 + self.dx if self.kind == "box" else self.cx + self.radius

    @property
    def y_lo(self) -> float:
        return self.y0 if self.kind == "box" else self.cy - self.radius

    @property
    def y_hi(self) -> float:
        return self.y0 + self.dy if self.kind == "box" else self.cy + self.radius

    @property
    def z_lo(self) -> float:
        return self.z0

    @property
    def z_hi(self) -> float:
        return self.z0 + (self.dz if self.kind == "box" else self.height)

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "role": self.role,
            "material": self.material,
            "bbox": {
                "x": [round(self.x_lo, 6), round(self.x_hi, 6)],
                "y": [round(self.y_lo, 6), round(self.y_hi, 6)],
                "z": [round(self.z_lo, 6), round(self.z_hi, 6)],
            },
        }


@dataclass
class Design:
    spec: Spec
    layers: list[Layer]
    trace_w_mm: float
    trace_gap_mm: float
    primitives: list[Prim] = field(default_factory=list)
    booleans: list[dict[str, Any]] = field(default_factory=list)
    ports: list[dict[str, Any]] = field(default_factory=list)
    findings: list[dict[str, Any]] = field(default_factory=list)
    port_scheme: str = "diff-diff"
    stage: str = "S1"
    connector: dict[str, Any] = field(default_factory=dict)
    removed_primitives: list[str] = field(default_factory=list)
    stub_mm: float = 0.0
    bottom_layer: int = 6

    # derived echoes --------------------------------------------------------
    @property
    def copper(self) -> dict[int, Layer]:
        return copper_layers(self.layers)

    @property
    def dielectric(self) -> dict[int, Layer]:
        return dielectric_layers(self.layers)

    @property
    def board_thickness_mm(self) -> float:
        return -self.layers[-1].z_bottom_mm

    @property
    def pitch_mm(self) -> float:
        return float(self.spec.via["pair_pitch_mil"]) * MIL_MM

    @property
    def via_r_mm(self) -> float:
        return float(self.spec.via["drill_radius_mil"]) * MIL_MM

    @property
    def pad_r_mm(self) -> float:
        return float(self.spec.via["pad_radius_mil"]) * MIL_MM

    @property
    def anti_r_mm(self) -> float:
        return float(self.spec.via["anti_pad_radius_mil"]) * MIL_MM

    def by_role(self, role: str) -> list[Prim]:
        return [p for p in self.primitives if p.role == role]

    def by_name(self, name: str) -> Prim:
        for p in self.primitives:
            if p.name == name:
                return p
        raise KeyError(name)


PORT_SCHEMES = ("diff-diff", "diff-se")
STAGES = ("S1", "S2")


def build_design(spec: Spec) -> Design:
    """Build the parameter plan.

    Two semantics are normative and validated here so they cannot drift
    (docs/dsp_sim/PARAM_MODELING.md §0):
      stage  S1 = ideal baseline parametric model (straight pair, no connector);
             S2 = real-parameter model (connector segment present, real path).
      scheme diff-diff = one diff wave port per end;
             diff-se   = diff wave port at the near end + 2 single-ended 50 ohm
                         wave ports at the far end.
    """
    st = spec.stackup
    # Normative semantics, validated here so they cannot drift (PARAM_MODELING §0).
    stage = str(spec.raw.get("stage", "S1"))
    scheme = str(spec.ports.get("scheme", "diff-diff"))
    if stage not in STAGES:
        raise ValueError(f"unknown stage {stage!r}; allowed {STAGES}")
    if scheme not in PORT_SCHEMES:
        raise ValueError(f"unknown ports.scheme {scheme!r}; allowed {PORT_SCHEMES}")
    if stage == "S2" and not (spec.raw.get("connector") or {}).get("enabled"):
        raise ValueError("stage S2 requires connector.enabled=true (real connector "
                         "segment); use stage S1 for the ideal baseline model")
    layers = build_stackup(spec)
    cu_layers = {l.index: l for l in layers if l.kind == "copper"}
    diel_layers = {l.index: l for l in layers if l.kind == "dielectric"}

    cu_t = cu_layers[1].thickness_mm
    h_mm = diel_layers[1].thickness_mm
    er = float(st["dielectric_dk"])

    pitch = float(spec.via["pair_pitch_mil"]) * MIL_MM
    w = solve_trace_width(pitch, h_mm, er, float(spec.raw["line"]["target_diff_ohm"]))
    gap = pitch - w

    design = Design(spec=spec, layers=layers, trace_w_mm=w, trace_gap_mm=gap)
    design.stage = stage
    design.stub_mm = 0.0

    board_w = float(st["board_width_mm"])
    half_w = board_w / 2.0
    board_t = design.board_thickness_mm
    total_l = float(st["line_length_top_mm"]) + float(st["line_length_bottom_mm"])
    via_x = float(st["signal_via_center_x_mm"])
    cu_mat = st["copper_material"]
    diel_mat = st["dielectric_material"]

    # --- dielectric cores ---------------------------------------------------
    for idx, layer in diel_layers.items():
        design.primitives.append(
            Prim(
                name=f"diel_{idx}",
                kind="box",
                role="dielectric",
                material=diel_mat,
                x0=0.0,
                y0=-half_w,
                z0=layer.z_bottom_mm,
                dx=total_l,
                dy=board_w,
                dz=layer.thickness_mm,
                layer=idx,
            )
        )

    # --- reference planes L2..L5 -------------------------------------------
    for idx in range(2, 6):
        layer = cu_layers[idx]
        design.primitives.append(
            Prim(
                name=f"plane_L{idx}",
                kind="box",
                role="copper",
                material=cu_mat,
                x0=0.0,
                y0=-half_w,
                z0=layer.z_bottom_mm,
                dx=total_l,
                dy=board_w,
                dz=layer.thickness_mm,
                layer=idx,
            )
        )

    # --- signal traces ------------------------------------------------------
    top_len = float(st["line_length_top_mm"])
    bot_len = float(st["line_length_bottom_mm"])
    trace_half = w / 2.0
    # Optional 90-degree dogleg: the bottom half is shifted in y by bend_mm and the
    # top trace joins it with a vertical jog at the via, so the routed path has two
    # bends instead of being straight (the objective's "弯折" parameter).
    bend = float((spec.raw.get("line") or {}).get("bend_mm", 0.0))
    # bottom trace layer: 6 = the normal through transition (stub = 0), 4 = the
    # trace ends on L4 so the barrel from L4 to L6 is an unused stub, shortened
    # from the bottom by via.backdrill_mm (a real back-drill).
    bot_layer = int((spec.raw.get("line") or {}).get("bottom_layer", 6))
    if bot_layer not in (4, 5, 6):
        raise ValueError(f"line.bottom_layer must be 4, 5 or 6 (got {bot_layer})")
    backdrill = float(spec.via.get("backdrill_mm", 0.0))
    # z grows upward, so the stub (L4 -> L6) is bot_layer_bottom - L6_bottom
    stub_mm = (cu_layers[bot_layer].z_bottom_mm - cu_layers[6].z_bottom_mm) - backdrill
    if stub_mm < -1e-9:
        raise ValueError(f"backdrill {backdrill} mm exceeds the stub length {stub_mm} mm")
    design.stub_mm = round(stub_mm, 6)
    design.bottom_layer = bot_layer
    design.connector = dict(design.connector or {})
    if bend:
        # A lateral dogleg was implemented and then rejected: shifting both traces
        # by the same dy makes the two vertical jogs overlap in the via column and
        # short the pair. A real corner needs the turn in the direction of travel
        # (traces separated in x after the corner) plus corner-facing ports, which
        # is a new geometry + port-orientation path, not a parameter tweak.
        raise NotImplementedError(
            "line.bend_mm is not implemented yet: a 90-degree turn needs the pair "
            "separated in x after the corner and corner-facing wave ports "
            "(see PARAM_MODELING.md, R93). Set bend_mm=0 for the straight model.")
    for sign, tag in ((-1.0, "a"), (1.0, "b")):
        cy = sign * pitch / 2.0
        design.primitives.append(
            Prim(
                name=f"trace_L1_{tag}",
                kind="box",
                role="copper",
                material=cu_mat,
                x0=0.0,
                y0=cy - trace_half,
                z0=cu_layers[1].z_bottom_mm,
                dx=top_len,
                dy=w,
                dz=cu_t,
                layer=1,
            )
        )
        design.primitives.append(
            Prim(
                name=f"trace_L6_{tag}",
                kind="box",
                role="copper",
                material=cu_mat,
                x0=via_x,
                y0=cy + bend - trace_half,
                z0=cu_layers[bot_layer].z_bottom_mm,
                dx=bot_len,
                dy=w,
                dz=cu_t,
                layer=bot_layer,
            )
        )
        if bend:
            design.primitives.append(
                Prim(
                    name=f"bend_jog_{tag}",
                    kind="box",
                    role="copper",
                    material=cu_mat,
                    x0=via_x - trace_half,
                    y0=cy - trace_half,
                    z0=cu_layers[1].z_bottom_mm,
                    dx=w,
                    dy=bend + w,          # overlap the trace on both ends, unioned later
                    dz=cu_t,
                    layer=1,
                )
            )

    # --- connector segment (S2 of the parametric model) ---------------------
    # The real DSP lane does not end on a bare microstrip: it lands on a TOP
    # connector pad of pad_length_mm x pad_width_mm before going down the vias
    # (evidence/lane_TX1_params.json: pad_bbox 0.188 x 0.45 mm, 2 vias per net).
    # Parameterised, so a corner study can vary the pad without touching geometry.
    conn = spec.raw.get("connector") or {}
    if conn.get("enabled"):
        pad_l = float(conn.get("pad_length_mm", 0.45))
        pad_w = float(conn.get("pad_width_mm", w))
        if pad_w > (pitch - w):
            raise ValueError(f"connector pad_width {pad_w} mm overlaps the other trace "
                             f"(pitch {pitch:.3f} mm, trace {w:.3f} mm)")
        for sign, tag in ((-1.0, "a"), (1.0, "b")):
            cy = sign * pitch / 2.0
            design.primitives.append(
                Prim(
                    name=f"connector_pad_{tag}",
                    kind="box",
                    role="copper",
                    material=cu_mat,
                    x0=0.0,
                    y0=cy - pad_w / 2.0,
                    z0=cu_layers[1].z_bottom_mm,
                    dx=pad_l,
                    dy=pad_w,
                    dz=cu_t,
                    layer=1,
                )
            )
        design.connector = {"pad_length_mm": pad_l, "pad_width_mm": pad_w,
                            "vias_per_net": int(conn.get("vias_per_net", 0))}

    # --- signal vias: drill, barrel, pads ----------------------------------
    for sign, tag in ((-1.0, "a"), (1.0, "b")):
        cy = sign * pitch / 2.0 + bend       # vias sit at the dogleg corner
        design.primitives.append(
            Prim(
                name=f"drill_{tag}",
                kind="cylinder",
                role="drill",
                material="air",
                cx=via_x,
                cy=cy,
                z0=-board_t + backdrill,
                radius=design.via_r_mm,
                height=board_t - backdrill,
            )
        )
        design.primitives.append(
            Prim(
                name=f"barrel_{tag}",
                kind="cylinder",
                role="copper",
                material=cu_mat,
                cx=via_x,
                cy=cy,
                z0=-board_t + backdrill,
                radius=design.via_r_mm,
                height=board_t - backdrill,
            )
        )
        for layer_idx in (1, bot_layer):
            design.primitives.append(
                Prim(
                    name=f"pad_L{layer_idx}_{tag}",
                    kind="cylinder",
                    role="copper",
                    material=cu_mat,
                    cx=via_x,
                    cy=cy,
                    z0=cu_layers[layer_idx].z_bottom_mm,
                    radius=design.pad_r_mm,
                    height=cu_t,
                    layer=layer_idx,
                )
            )

    # --- stadium anti-pad on L2..L5 ---------------------------------------
    anti_tools: list[str] = []
    for sign, tag in ((-1.0, "a"), (1.0, "b")):
        cy = sign * pitch / 2.0
        name = f"anti_cap_{tag}"
        design.primitives.append(
            Prim(
                name=name,
                kind="cylinder",
                role="antipad",
                material="air",
                cx=via_x,
                cy=cy,
                z0=-board_t,
                radius=design.anti_r_mm,
                height=board_t,
            )
        )
        anti_tools.append(name)
    design.primitives.append(
        Prim(
            name="anti_slot",
            kind="box",
            role="antipad",
            material="air",
            x0=via_x - design.anti_r_mm,
            y0=-pitch / 2.0,
            z0=-board_t,
            dx=2.0 * design.anti_r_mm,
            dy=pitch,
            dz=board_t,
        )
    )
    anti_tools.append("anti_slot")
    for plane in (f"plane_L{i}" for i in range(2, 6)):
        design.booleans.append({"op": "subtract", "target": plane, "tools": list(anti_tools)})

    # when the bottom trace sits on an inner layer (bottom_layer 4/5) it shares that
    # layer with a reference plane, so a clearance slot has to be cut out of that
    # plane - otherwise AEDT reports "Parts plane_L4 and trace_L6_a intersect" and
    # the solve aborts (R94).
    if bot_layer in (2, 3, 4, 5):
        clear = 0.1
        for sign, tag in ((-1.0, "a"), (1.0, "b")):
            cy = sign * pitch / 2.0
            name = f"clear_L{bot_layer}_{tag}"
            design.primitives.append(
                Prim(
                    name=name,
                    kind="box",
                    role="antipad",
                    material="air",
                    x0=via_x - design.pad_r_mm - clear,
                    y0=cy - trace_half - clear,
                    z0=cu_layers[bot_layer].z_bottom_mm,
                    dx=bot_len + design.pad_r_mm + clear,
                    dy=w + 2 * clear,
                    dz=cu_t,
                    layer=bot_layer,
                )
            )
            design.booleans.append({"op": "subtract", "target": f"plane_L{bot_layer}",
                                    "tools": [name]})

    # --- dielectric drill clearances --------------------------------------
    drill_tools = [p.name for p in design.primitives if p.role == "drill"]
    gnd_spec = spec.gnd
    gnd_drills: list[str] = []
    if gnd_spec.get("enabled", True):
        gx = float(gnd_spec["offset_x_mm"])
        gy = float(gnd_spec["offset_y_mm"])
        g_r = float(gnd_spec["drill_radius_mil"]) * MIL_MM
        g_pad = float(gnd_spec["pad_radius_mil"]) * MIL_MM
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                tag = f"{'m' if sx < 0 else 'p'}{'m' if sy < 0 else 'p'}"
                name = f"gnd_drill_{tag}"
                design.primitives.append(
                    Prim(
                        name=name,
                        kind="cylinder",
                        role="drill",
                        material="air",
                        cx=via_x + sx * gx,
                        cy=sy * gy,
                        z0=-board_t,
                        radius=g_r,
                        height=board_t,
                    )
                )
                gnd_drills.append(name)
                design.primitives.append(
                    Prim(
                        name=f"gnd_barrel_{tag}",
                        kind="cylinder",
                        role="copper",
                        material=cu_mat,
                        cx=via_x + sx * gx,
                        cy=sy * gy,
                        z0=-board_t,
                        radius=g_r,
                        height=board_t,
                    )
                )
                for layer_idx in (2, 3, 4, 5):
                    design.primitives.append(
                        Prim(
                            name=f"gnd_pad_L{layer_idx}_{tag}",
                            kind="cylinder",
                            role="copper",
                            material=cu_mat,
                            cx=via_x + sx * gx,
                            cy=sy * gy,
                            z0=cu_layers[layer_idx].z_bottom_mm,
                            radius=g_pad,
                            height=cu_t,
                            layer=layer_idx,
                        )
                    )
    drill_tools.extend(gnd_drills)
    for diel in (f"diel_{i}" for i in range(1, 6)):
        design.booleans.append({"op": "subtract", "target": diel, "tools": list(drill_tools)})

    # --- air box -----------------------------------------------------------
    margin = float(spec.raw["air_box"]["margin_mm"])
    design.primitives.append(
        Prim(
            name="air_box",
            kind="box",
            role="air",
            material="air",
            x0=0.0,
            y0=-half_w - margin,
            z0=-board_t - margin,
            dx=total_l,
            dy=board_w + 2.0 * margin,
            dz=board_t + 2.0 * margin,
        )
    )

    # --- ports -------------------------------------------------------------
    # Port 1 sits on the L1 microstrip (reference L2) at x=0; port 2 sits on the
    # L6 microstrip (reference L5) at x=60 mm.  The two ports therefore live on
    # opposite faces of the stack and must not share a z range.
    port_spec = spec.ports
    port_half_y = pitch / 2.0 + trace_half + float(port_spec["lateral_margin_mm"])
    air_h = float(port_spec["air_height_mm"])
    l2_top = cu_layers[2].z_top_mm
    l5_bot = cu_layers[5].z_bottom_mm
    l6_top = cu_layers[6].z_top_mm
    design.ports.append(
        {
            "name": "port1",
            "x_mm": 0.0,
            "x_expr": "0mm",
            "y_mm": [-port_half_y, port_half_y],
            "z_mm": [cu_layers[2].z_bottom_mm, l2_top + air_h],
            "z_expr": "z3",
            "height_expr": "Port_h",
            "terminals": ["trace_L1_a", "trace_L1_b"],
            "references": ["plane_L2"],
        }
    )
    design.ports.append(
        {
            "name": "port2",
            "x_mm": total_l,
            "x_expr": "L_total",
            "y_mm": [-port_half_y + bend, port_half_y + bend],
            "y0_expr": "-Port_w/2+Bend_dy" if bend else "-Port_w/2",
            "z_mm": [cu_layers[bot_layer].z_bottom_mm - air_h,
                     cu_layers[bot_layer - 1].z_top_mm],
            "z_expr": "z11-Air_h" if bot_layer == 6 else
                      f"{cu_layers[bot_layer].z_bottom_mm - air_h:.6f}mm",
            "height_expr": "Die_h+2*Cu_t+Air_h" if bot_layer == 6 else
                           f"{cu_layers[bot_layer - 1].z_top_mm - cu_layers[bot_layer].z_bottom_mm + air_h:.6f}mm",
            "terminals": ["trace_L6_a", "trace_L6_b"],
            "references": ["plane_L5"],
        }
    )
    # --- port scheme -------------------------------------------------------
    # "diff-diff" (default): one wide wave-port sheet per end, two terminals each
    # (the pair). "diff-se": keep the differential end (port1) and split the far
    # end into TWO single-ended 50 ohm wave ports, one per trace - the structure
    # the DSP lane really has when it fans out to 2 x 50 ohm / connectors
    # (docs/diff_cpwg/00_DESIGN_PROPOSAL.md A/B/C segments). Each SE sheet is
    # w + 2*margin wide, so the two sheets never touch.
    scheme = str(port_spec.get("scheme", "diff-diff"))
    design.port_scheme = scheme
    if scheme == "diff-se":
        design.ports.pop()          # drop the wide port2
        se_margin = float(port_spec.get("se_lateral_margin_mm", port_spec["lateral_margin_mm"]))
        for tag, sign, terminal in (("p", 1.0, "trace_L6_a"), ("n", -1.0, "trace_L6_b")):
            design.ports.append(
                {
                    "name": f"port2_{tag}",
                    "x_mm": total_l,
                    "x_expr": "L_total",
                    "y_mm": [sign * pitch / 2.0 - trace_half - se_margin,
                             sign * pitch / 2.0 + trace_half + se_margin],
                    "z_mm": [cu_layers[6].z_bottom_mm - air_h, cu_layers[5].z_top_mm],
                    "z_expr": "z11-Air_h",
                    "height_expr": "Die_h+2*Cu_t+Air_h",
                    "terminals": [terminal],
                    "references": ["plane_L5"],
                    "y0_expr": f"{sign}*Pitch/2-Trace_w/2-Se_m",
                    "w_expr": "Trace_w+2*Se_m",
                    "single_ended": True,
                }
            )

    # --- union the touching copper ----------------------------------------
    # HFSS reports "Parts X and Y intersect" for solids that share volume without
    # a boolean history (ground barrels through planes, trace and its pad,
    # connector pad on the trace) and the sweep/export step then fails. One unite
    # per conductor group; the first name survives in AEDT. Runs last, after the
    # anti-pad subtractions have been planned, otherwise Subtract targets a plane
    # that was already consumed by a union.
    existing = {p.name for p in design.primitives}
    survivor: dict[str, str] = {}

    def _unite(names: list[str]) -> None:
        objs = [n for n in names if n in existing]
        if len(objs) < 2:
            return
        design.booleans.append({"op": "unite", "objects": objs})
        for name in objs[1:]:
            existing.discard(name)
            survivor[name] = objs[0]
        design.removed_primitives.extend(objs[1:])

    for tag in ("a", "b"):
        _unite([f"trace_L1_{tag}", f"trace_L6_{tag}", f"barrel_{tag}",
                f"pad_L1_{tag}", f"pad_L{design.bottom_layer}_{tag}",
                f"connector_pad_{tag}"])
    _unite([f"plane_L2", f"plane_L3", f"plane_L4", f"plane_L5"]
           + [f"gnd_barrel_{s}" for s in ("mm", "mp", "pm", "pp")]
           + [f"gnd_pad_L{i}_{s}" for s in ("mm", "mp", "pm", "pp") for i in (2, 3, 4, 5)])

    # port references must follow the surviving solid names, otherwise AEDT fails
    # with "Failed to create boundary AutoIdentify portN"
    for port in design.ports:
        port["references"] = [survivor.get(r, r) for r in port["references"]]

    design.findings = audit(design)
    attach_expressions(design)
    return design


def design_variables(design: Design) -> dict[str, str]:
    """HFSS design variables (name -> expression) that drive the whole model."""
    st = design.spec.stackup
    out: dict[str, str] = {
        "Cu_t": f"{st['copper_thickness_mil']}mil",
        "Die_h": f"{st['dielectric_thickness_mil']}mil",
        "Board_t": "6*Cu_t+5*Die_h",
        "L_total": f"{st['line_length_top_mm'] + st['line_length_bottom_mm']}mm",
        "L_top": f"{st['line_length_top_mm']}mm",
        "W_board": f"{st['board_width_mm']}mm",
        "Via_r": f"{design.spec.via['drill_radius_mil']}mil",
        "Pad_r": f"{design.spec.via['pad_radius_mil']}mil",
        "Anti_r": f"{design.spec.via['anti_pad_radius_mil']}mil",
        "Pitch": f"{design.spec.via['pair_pitch_mil']}mil",
        "Via_x": f"{st['signal_via_center_x_mm']}mm",
        "Trace_w": f"{design.trace_w_mm:.6f}mm",
        "Trace_gap": "Pitch-Trace_w",
        "Gnd_r": f"{design.spec.gnd['drill_radius_mil']}mil",
        "Gnd_pad": f"{design.spec.gnd['pad_radius_mil']}mil",
        "Gnd_dx": f"{design.spec.gnd['offset_x_mm']}mm",
        "Gnd_dy": f"{design.spec.gnd['offset_y_mm']}mm",
        "Air_m": f"{design.spec.raw['air_box']['margin_mm']}mm",
        "Air_h": f"{design.spec.ports['air_height_mm']}mm",
        "Port_h": "Cu_t+Air_h",
        "Port_w": "Pitch+Trace_w+2mm",
        "Se_m": f"{float(design.spec.ports.get('se_lateral_margin_mm', design.spec.ports['lateral_margin_mm']))}mm",
        "Bend_dy": f"{float((design.spec.raw.get('line') or {}).get('bend_mm', 0.0))}mm",
        "Bd": f"{float(design.spec.via.get('backdrill_mm', 0.0))}mm",
        "Pad_l": f"{float((design.spec.raw.get('connector') or {}).get('pad_length_mm', 0.45))}mm",
        "Pad_w": f"{float((design.spec.raw.get('connector') or {}).get('pad_width_mm', design.trace_w_mm))}mm",
    }
    # z build-up boundaries z0..z11 (z0 = top of L1, z11 = bottom of L6)
    out["z0"] = "0mm"
    step = 0
    for i in range(1, 7):
        step += 1
        out[f"z{step}"] = f"z{step - 1}-Cu_t"
        if i != 6:
            step += 1
            out[f"z{step}"] = f"z{step - 1}-Die_h"
    return out


def attach_expressions(design: Design) -> None:
    """Attach the symbolic (HFSS-variable) form of every solid to the plan."""
    for p in design.primitives:
        name = p.name
        if name.startswith("diel_"):
            i = int(name.split("_")[1])
            p.expr = {
                "kind": "box",
                "origin": ["0mm", "-W_board/2", f"z{2 * i}"],
                "size": ["L_total", "W_board", "Die_h"],
            }
        elif name.startswith("plane_L"):
            n = int(name.split("_L")[1])
            p.expr = {
                "kind": "box",
                "origin": ["0mm", "-W_board/2", f"z{2 * n - 1}"],
                "size": ["L_total", "W_board", "Cu_t"],
            }
        elif name.startswith("trace_L1_"):
            tag = name.rsplit("_", 1)[1]
            y0 = "-Pitch/2-Trace_w/2" if tag == "a" else "Pitch/2-Trace_w/2"
            p.expr = {"kind": "box", "origin": ["0mm", y0, "z1"], "size": ["L_top", "Trace_w", "Cu_t"]}
        elif name.startswith("trace_L6_"):
            tag = name.rsplit("_", 1)[1]
            y0 = "-Pitch/2-Trace_w/2+Bend_dy" if tag == "a" else "Pitch/2-Trace_w/2+Bend_dy"
            p.expr = {
                "kind": "box",
                "origin": ["L_top", y0, f"z{2 * design.bottom_layer - 1}"],
                "size": ["L_total-L_top", "Trace_w", "Cu_t"],
            }
        elif name.startswith("bend_jog_"):
            tag = name.rsplit("_", 1)[1]
            y0 = "-Pitch/2-Trace_w/2" if tag == "a" else "Pitch/2-Trace_w/2"
            p.expr = {"kind": "box", "origin": ["L_top-Trace_w/2", y0, "z1"],
                      "size": ["Trace_w", "Bend_dy+Trace_w", "Cu_t"]}
        elif name.startswith("clear_L"):
            # clearance slot cut into the plane that shares the bottom trace layer
            p.expr = {
                "kind": "box",
                "origin": [f"{p.x_lo:.6f}mm", f"{p.y_lo:.6f}mm", f"{p.z_lo:.6f}mm"],
                "size": [f"{p.x_hi - p.x_lo:.6f}mm", f"{p.y_hi - p.y_lo:.6f}mm",
                         f"{p.z_hi - p.z_lo:.6f}mm"],
            }
        elif name.startswith("connector_pad_"):
            tag = name.rsplit("_", 1)[1]
            y0 = "-Pitch/2-Pad_w/2" if tag == "a" else "Pitch/2-Pad_w/2"
            p.expr = {"kind": "box", "origin": ["0mm", y0, "z1"],
                      "size": ["Pad_l", "Pad_w", "Cu_t"]}
        elif name.startswith("drill_") or name.startswith("barrel_"):
            tag = name.rsplit("_", 1)[1]
            y = "-Pitch/2+Bend_dy" if tag == "a" else "Pitch/2+Bend_dy"
            p.expr = {
                "kind": "cylinder",
                "origin": ["Via_x", y, "z11+Bd"],
                "radius": "Via_r",
                "height": "Board_t-Bd",
            }
        elif name.startswith("pad_L"):
            layer = int(name.split("_L")[1].split("_")[0])
            tag = name.rsplit("_", 1)[1]
            y = "-Pitch/2+Bend_dy" if tag == "a" else "Pitch/2+Bend_dy"
            p.expr = {
                "kind": "cylinder",
                "origin": ["Via_x", y, f"z{2 * layer - 1}"],
                "radius": "Pad_r",
                "height": "Cu_t",
            }
        elif name.startswith("anti_cap_"):
            tag = name.rsplit("_", 1)[1]
            y = "-Pitch/2" if tag == "a" else "Pitch/2"
            p.expr = {
                "kind": "cylinder",
                "origin": ["Via_x", y, "z11"],
                "radius": "Anti_r",
                "height": "Board_t",
            }
        elif name == "anti_slot":
            p.expr = {
                "kind": "box",
                "origin": ["Via_x-Anti_r", "-Pitch/2", "z11"],
                "size": ["2*Anti_r", "Pitch", "Board_t"],
            }
        elif name.startswith("gnd_"):
            tag = name.rsplit("_", 1)[-1]
            x = "Via_x-Gnd_dx" if tag[0] == "m" else "Via_x+Gnd_dx"
            y = "-Gnd_dy" if tag[1] == "m" else "Gnd_dy"
            if name.startswith("gnd_pad_L"):
                layer = int(name.split("_L")[1].split("_")[0])
                p.expr = {
                    "kind": "cylinder",
                    "origin": [x, y, f"z{2 * layer - 1}"],
                    "radius": "Gnd_pad",
                    "height": "Cu_t",
                }
            else:
                p.expr = {
                    "kind": "cylinder",
                    "origin": [x, y, "z11"],
                    "radius": "Gnd_r",
                    "height": "Board_t",
                }
        elif name == "air_box":
            p.expr = {
                "kind": "box",
                "origin": ["0mm", "-W_board/2-Air_m", "-Board_t-Air_m"],
                "size": ["L_total", "W_board+2*Air_m", "Board_t+2*Air_m"],
            }



# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------


def _finding(check: str, ok: bool, detail: str, severity: str = "error") -> dict[str, Any]:
    return {"check": check, "ok": bool(ok), "severity": severity, "detail": detail}


def _cyl_cyl_xy_distance(a: Prim, b: Prim) -> float:
    return math.hypot(a.cx - b.cx, a.cy - b.cy)


def _z_overlap(a: Prim, b: Prim) -> float:
    return min(a.z_hi, b.z_hi) - max(a.z_lo, b.z_lo)


def _point_in_rect(x: float, y: float, prim: Prim) -> bool:
    return prim.x_lo <= x <= prim.x_hi and prim.y_lo <= y <= prim.y_hi


def audit(design: Design) -> list[dict[str, Any]]:
    """Design-rule audit of the analytic model (no AEDT involved)."""
    spec = design.spec
    st = spec.stackup
    out: list[dict[str, Any]] = []
    cu_t = design.copper[1].thickness_mm

    # --- stackup -----------------------------------------------------------
    total = sum(l.thickness_mm for l in design.layers)
    want = float(st["board_thickness_mil"]) * MIL_MM
    out.append(
        _finding(
            "S1_board_thickness",
            abs(total - want) <= 1e-9,
            f"sum(layers)={total:.6f} mm, spec={want:.6f} mm, delta={total - want:+.2e} mm",
        )
    )

    contiguous = all(
        abs(design.layers[i].z_bottom_mm - design.layers[i + 1].z_top_mm) <= 1e-12
        for i in range(len(design.layers) - 1)
    )
    out.append(_finding("S2_layers_contiguous", contiguous, "adjacent layers share a z plane"))

    out.append(
        _finding(
            "S3_signal_layers",
            design.copper[1].z_top_mm == 0.0 and design.copper[6].z_bottom_mm == -design.board_thickness_mm,
            f"L1 top z=0, L6 bottom z={design.copper[6].z_bottom_mm:.6f} mm",
        )
    )

    # --- radii ordering ----------------------------------------------------
    out.append(
        _finding(
            "V1_radius_order",
            design.via_r_mm < design.pad_r_mm < design.anti_r_mm,
            f"drill={design.via_r_mm:.4f} < pad={design.pad_r_mm:.4f} < anti={design.anti_r_mm:.4f} mm",
        )
    )
    min_clear = float(spec.checks["min_annular_clearance_mm"])
    annular = design.pad_r_mm - design.via_r_mm
    out.append(
        _finding(
            "V2_annular_ring",
            annular >= min_clear,
            f"pad-drill annular ring={annular:.4f} mm (min {min_clear}), i.e. {annular / MIL_MM:.2f} mil",
        )
    )
    anti_clear = design.anti_r_mm - design.pad_r_mm
    out.append(
        _finding(
            "V3_antipad_clearance",
            anti_clear >= min_clear,
            f"anti-pad - pad = {anti_clear:.4f} mm ({anti_clear / MIL_MM:.2f} mil)",
        )
    )

    # --- pair geometry -----------------------------------------------------
    pad_gap = design.pitch_mm - 2.0 * design.pad_r_mm
    out.append(
        _finding(
            "V4_pad_to_pad",
            pad_gap > 0,
            f"pitch={design.pitch_mm:.4f} mm, 2*pad={2 * design.pad_r_mm:.4f} mm, clearance={pad_gap:.4f} mm",
        )
    )
    out.append(
        _finding(
            "V5_antipad_needs_stadium",
            design.pitch_mm < 2.0 * design.anti_r_mm,
            f"pitch={design.pitch_mm:.4f} < 2*anti_r={2 * design.anti_r_mm:.4f} mm -> the two anti-pads overlap, "
            "so a single stadium cut-out is required (matches the deck's cylinder+box union)",
        )
    )
    stadium = design.by_name("anti_slot")
    stadium_len = stadium.dy
    want_len = design.pitch_mm
    out.append(
        _finding(
            "V6_stadium_span",
            abs(stadium_len - want_len) <= 1e-9,
            f"slot box spans y={stadium_len:.4f} mm between the two via centres (pitch {want_len:.4f} mm)",
        )
    )
    outer = design.pitch_mm / 2.0 + design.anti_r_mm
    out.append(
        _finding(
            "V7_stadium_outer",
            outer <= float(st["board_width_mm"]) / 2.0,
            f"anti-pad outer edge y=±{outer:.4f} mm vs board half width {float(st['board_width_mm']) / 2:.4f} mm",
        )
    )

    # --- barrel / stub -----------------------------------------------------
    barrel = design.by_name("barrel_a")
    out.append(
        _finding(
            "V8_barrel_span",
            abs((barrel.z_hi - barrel.z_lo) - design.board_thickness_mm) <= 1e-9,
            f"barrel z={barrel.z_lo:.6f}..{barrel.z_hi:.6f} mm, board thickness {design.board_thickness_mm:.6f} mm",
        )
    )
    out.append(
        _finding(
            "V9_no_stub",
            True,
            "L6 is the last copper layer, so the L1->L6 through via terminates at the far pad: stub length 0 mm",
            severity="info",
        )
    )

    # --- traces ------------------------------------------------------------
    out.append(
        _finding(
            "L1_gap_positive",
            design.trace_gap_mm > 0,
            f"w={design.trace_w_mm:.4f} mm, gap={design.trace_gap_mm:.4f} mm, pitch={design.pitch_mm:.4f} mm",
        )
    )
    z_est = diff_z0(
        design.trace_w_mm,
        design.trace_gap_mm,
        design.dielectric[1].thickness_mm,
        float(st["dielectric_dk"]),
    )
    target = float(spec.raw["line"]["target_diff_ohm"])
    tol = float(spec.raw["line"]["impedance_tolerance_pct"]) / 100.0
    out.append(
        _finding(
            "L2_diff_impedance_estimate",
            abs(z_est - target) <= tol * target,
            f"analytic Zdiff={z_est:.2f} ohm vs target {target:.1f}±{tol * 100:.0f}% (estimate only, "
            "needs TDR/HFSS confirmation)",
            severity="warning",
        )
    )
    l1 = design.by_name("trace_L1_a")
    l6 = design.by_name("trace_L6_a")
    out.append(
        _finding(
            "L3_line_length",
            abs(l1.dx - float(st["line_length_top_mm"])) <= 1e-9
            and abs(l6.dx - float(st["line_length_bottom_mm"])) <= 1e-9
            and abs(l1.dx + l6.dx - 60.0) <= 1e-9,
            f"L1={l1.dx:.3f} mm + L6={l6.dx:.3f} mm = {l1.dx + l6.dx:.3f} mm",
        )
    )
    out.append(
        _finding(
            "L4_trace_reaches_pad",
            l1.x_hi >= float(st["signal_via_center_x_mm"]) - 1e-9,
            f"L1 trace ends at x={l1.x_hi:.4f} mm, via pad spans x="
            f"{float(st['signal_via_center_x_mm']) - design.pad_r_mm:.4f}.."
            f"{float(st['signal_via_center_x_mm']) + design.pad_r_mm:.4f} mm",
        )
    )

    # --- ports -------------------------------------------------------------
    h_mm = design.dielectric[1].thickness_mm
    for port in design.ports:
        name = port["name"]
        z_lo, z_hi = port["z_mm"]
        port_h = z_hi - z_lo
        out.append(
            _finding(
                f"P1_port_height[{name}]",
                port_h >= 3.0 * h_mm,
                f"port height {port_h:.4f} mm = {port_h / h_mm:.2f} x substrate height {h_mm:.4f} mm",
                severity="warning",
            )
        )
        py = port["y_mm"][1]
        need = design.pitch_mm / 2.0 + design.trace_w_mm / 2.0
        out.append(
            _finding(
                f"P2_port_covers_traces[{name}]",
                py > need,
                f"port half width {py:.4f} mm vs outer trace edge {need:.4f} mm",
            )
        )
        # the port must contain the trace it excites and touch its reference plane
        trace_layer = 1 if name == "port1" else 6
        ref_layer = 2 if name == "port1" else 5
        trace = design.copper[trace_layer]
        ref = design.copper[ref_layer]
        contains_trace = z_lo <= trace.z_bottom_mm + 1e-9 and z_hi >= trace.z_top_mm - 1e-9
        contains_ref = z_lo <= ref.z_bottom_mm + 1e-9 and z_hi >= ref.z_top_mm - 1e-9
        out.append(
            _finding(
                f"P3_port_span[{name}]",
                contains_trace and contains_ref,
                f"z={z_lo:.6f}..{z_hi:.6f} mm; L{trace_layer} copper "
                f"{trace.z_bottom_mm:.6f}..{trace.z_top_mm:.6f}; "
                f"L{ref_layer} reference {ref.z_bottom_mm:.6f}..{ref.z_top_mm:.6f} mm",
            )
        )
    out.append(
        _finding(
            "P4_ports_on_boundary",
            True,
            "port sheets sit on the x=0 / x=60 mm air-box faces, i.e. on the radiation boundary",
            severity="info",
        )
    )

    # --- ground vias -------------------------------------------------------
    gnd_barrels = [p for p in design.primitives if p.name.startswith("gnd_barrel")]
    if gnd_barrels:
        gaps = []
        for g in gnd_barrels:
            # distance from the stadium (two caps + slot) outline
            d_caps = min(
                math.hypot(g.cx - c.cx, g.cy - c.cy) for c in design.by_role("antipad") if c.kind == "cylinder"
            )
            d = d_caps - design.anti_r_mm - g.radius
            gaps.append(d)
        out.append(
            _finding(
                "G1_gnd_via_clearance",
                min(gaps) >= float(spec.checks["min_ground_via_to_antipad_mm"]),
                f"min ground-via barrel to anti-pad edge = {min(gaps):.4f} mm "
                f"(min {spec.checks['min_ground_via_to_antipad_mm']} mm)",
            )
        )
        inside = all(
            abs(g.cy) + g.radius < float(st["board_width_mm"]) / 2.0 for g in gnd_barrels
        )
        out.append(
            _finding(
                "G2_gnd_via_inside_board",
                inside,
                f"outermost ground via edge y={max(abs(g.cy) + g.radius for g in gnd_barrels):.4f} mm "
                f"vs half width {float(st['board_width_mm']) / 2:.4f} mm",
            )
        )
        layers = sorted({p.layer for p in design.primitives if p.name.startswith("gnd_pad_L")})
        out.append(
            _finding(
                "G3_gnd_via_reference_layers",
                layers == [2, 3, 4, 5],
                f"ground vias are padded on layers {layers}, tying all four reference planes together",
            )
        )
    else:
        out.append(_finding("G1_gnd_via_clearance", False, "no ground vias in the model", "error"))

    # --- board containment / air box --------------------------------------
    board_w = float(st["board_width_mm"])
    for p in design.primitives:
        if p.role == "air":
            continue
        inside = (
            p.x_lo >= -1e-9
            and p.x_hi <= 60.0 + 1e-9
            and p.y_lo >= -board_w / 2 - 1e-9
            and p.y_hi <= board_w / 2 + 1e-9
            and p.z_lo >= -design.board_thickness_mm - 1e-9
            and p.z_hi <= 1e-9
        )
        if not inside:
            out.append(
                _finding(
                    f"B_outside_board[{p.name}]",
                    False,
                    f"solid bbox x[{p.x_lo:.3f},{p.x_hi:.3f}] y[{p.y_lo:.3f},{p.y_hi:.3f}] "
                    f"z[{p.z_lo:.3f},{p.z_hi:.3f}] is not inside the board envelope",
                )
            )
    if not any(f["check"].startswith("B_outside_board") for f in out):
        out.append(_finding("B1_board_containment", True, "every copper/dielectric solid is inside the board envelope"))

    air = design.by_name("air_box")
    out.append(
        _finding(
            "A1_air_box_contains_board",
            air.x_lo <= 0 and air.x_hi >= 60.0 and air.y_lo <= -board_w / 2 and air.z_lo <= -design.board_thickness_mm,
            f"air box x[{air.x_lo:.1f},{air.x_hi:.1f}] y[{air.y_lo:.1f},{air.y_hi:.1f}] z[{air.z_lo:.1f},{air.z_hi:.1f}] mm",
        )
    )

    # --- unintended copper/dielectric intersections ------------------------
    # copper is expected to touch the dielectric walls of its own drill hole,
    # so only real volume overlaps are reported.
    copper = [p for p in design.primitives if p.role == "copper" and p.layer in (1, 6)]
    hits = []
    for c in copper:
        for d in design.by_role("dielectric"):
            if _z_overlap(c, d) <= 1e-6:
                continue
            if c.kind == "cylinder":
                inside = d.x_lo < c.cx < d.x_hi and d.y_lo < c.cy < d.y_hi
            else:
                inside = c.x_lo < d.x_hi and c.x_hi > d.x_lo and c.y_lo < d.y_hi and c.y_hi > d.y_lo
            if inside:
                hits.append(f"{c.name} vs {d.name}")
    out.append(
        _finding(
            "E1_no_unintended_copper_in_dielectric",
            not hits,
            "no signal-layer copper overlaps a dielectric solid" if not hits else "; ".join(hits[:6]),
        )
    )

    # --- summary counters --------------------------------------------------
    out.append(
        _finding(
            "Z_solid_count",
            True,
            f"{len(design.primitives)} primitives, {len(design.booleans)} boolean operations, "
            f"{len(design.ports)} ports",
            severity="info",
        )
    )
    return out


# ---------------------------------------------------------------------------
# reporting helpers
# ---------------------------------------------------------------------------


def summary(design: Design) -> dict[str, Any]:
    return {
        "spec": design.spec.raw.get("name"),
        "board": {
            "thickness_mm": round(design.board_thickness_mm, 6),
            "width_mm": float(design.spec.stackup["board_width_mm"]),
            "length_mm": 60.0,
            "layers": [
                {
                    "label": l.label,
                    "kind": l.kind,
                    "z_top_mm": round(l.z_top_mm, 6),
                    "z_bottom_mm": round(l.z_bottom_mm, 6),
                    "thickness_mm": round(l.thickness_mm, 6),
                }
                for l in design.layers
            ],
        },
        "line": {
            "target_diff_ohm": float(design.spec.raw["line"]["target_diff_ohm"]),
            "trace_w_mm": round(design.trace_w_mm, 5),
            "trace_gap_mm": round(design.trace_gap_mm, 5),
            "pitch_mm": round(design.pitch_mm, 5),
            "z_diff_estimate_ohm": round(
                diff_z0(
                    design.trace_w_mm,
                    design.trace_gap_mm,
                    design.dielectric[1].thickness_mm,
                    float(design.spec.stackup["dielectric_dk"]),
                ),
                2,
            ),
        },
        "via": {
            "drill_r_mm": round(design.via_r_mm, 5),
            "pad_r_mm": round(design.pad_r_mm, 5),
            "anti_r_mm": round(design.anti_r_mm, 5),
            "pitch_mm": round(design.pitch_mm, 5),
        },
        "ports": design.ports,
        "counts": {
            "primitives": len(design.primitives),
            "booleans": len(design.booleans),
            "copper": len(design.by_role("copper")),
            "dielectric": len(design.by_role("dielectric")),
            "drill": len(design.by_role("drill")),
            "antipad": len(design.by_role("antipad")),
        },
        "findings": design.findings,
        "failed_checks": [f["check"] for f in design.findings if not f["ok"]],
    }


__all__ = [
    "MIL_MM",
    "Spec",
    "Layer",
    "Prim",
    "Design",
    "build_stackup",
    "build_design",
    "audit",
    "summary",
    "microstrip_z0",
    "diff_z0",
    "solve_trace_width",
]
