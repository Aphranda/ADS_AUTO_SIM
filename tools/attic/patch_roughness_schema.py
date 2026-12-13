#!/usr/bin/env python3
"""One-off patch: add copper `conductivity` to the stackup schema and material creation.

Roughness is emulated through an effective conductivity (Hammerstad): for 0.8 um
RMS HVLP2 at 67 GHz, K ~= 1.85, sigma_eff = 5.8e7 / K^2 ~= 3.14e7 S/m.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def patch_config() -> None:
    path = REPO / "src/simads/config/stackups.py"
    text = path.read_text(encoding="utf-8")
    if "conductivity" in text:
        print("config already patched")
        return
    text = text.replace(
        "    er: float | None = None\n    loss_tangent: float | None = None",
        "    er: float | None = None\n    loss_tangent: float | None = None\n    conductivity: float | None = None",
        1,
    )
    text = text.replace(
        '            "loss_tangent": self.loss_tangent,',
        '            "loss_tangent": self.loss_tangent,\n            "conductivity": self.conductivity,',
        1,
    )
    path.write_text(text, encoding="utf-8")
    print("config patched")


def patch_hfss() -> None:
    path = REPO / "src/simads/hfss/stackup.py"
    text = path.read_text(encoding="utf-8")
    if "conductivity is not None" in text:
        print("hfss already patched")
        return
    anchor = "        if material.er is None:"
    insert = """        if material.kind == "conductor" and material.conductivity is not None:
            created = app.materials.add_material(
                material.name,
                properties={"conductivity": float(material.conductivity)},
            )
            if created:
                created.conductivity = float(material.conductivity)
                created.update()
            continue
"""
    text = text.replace(anchor, insert + anchor, 1)
    path.write_text(text, encoding="utf-8")
    print("hfss patched")


def make_rough_variant() -> None:
    src = REPO / "config/stackups/TU933P_2L_TOP.json"
    data = json.loads(src.read_text(encoding="utf-8"))
    data["stackup_id"] = "TU933P_2L_TOP_ROUGH"
    data["name"] = "TU-933+ L1/L2 with HVLP2 roughness (effective conductivity)"
    data["notes"] = (data.get("notes") or "") + \
        " Copper roughness emulated via effective conductivity 3.14e7 S/m (Hammerstad K=1.85 @67 GHz, 0.8 um RMS)."
    copper = data["materials"]["COPPER"]
    copper["conductivity"] = 31400000.0
    copper["hfss_material"] = "CU_HVLP2_ROUGH"
    dest = REPO / "config/stackups/TU933P_2L_TOP_rough.json"
    dest.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", dest)


if __name__ == "__main__":
    patch_config()
    patch_hfss()
    make_rough_variant()
