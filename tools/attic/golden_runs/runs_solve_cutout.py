#!/usr/bin/env python3
"""Solve any HFSS 3D Layout cutout at low frequency and export an s4p.

Arguments (all optional, positional):
    project aedb     default: TX1_2L.aedb
    s4p out          default: results/golden_TX1_2L.s4p
    json out         default: runs/solve_cutout.json
    tag              default: "TX1_2L"

Records AEDT's own -Logfile so a solver error is quoted as evidence, not guessed.
"""
import json
import sys
import threading
import time
from copy import deepcopy
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Hfss3dLayout, settings  # noqa: E402
from ansys.aedt.core.modules.setup_templates import (  # noqa: E402
    HFSS3DLayout_AdaptiveFrequencyData,
    HFSS3DLayout_AdaptiveSettings,
)
from simads.hfss import layout_ops  # noqa: E402

ARGV = sys.argv[1:]
PROJ = Path(ARGV[0]) if len(ARGV) > 0 else REPO / "projects/dsp_cpwg_baseline/golden/run/cutout/TX1_2L.aedb"
S4P = Path(ARGV[1]) if len(ARGV) > 1 else REPO / "projects/dsp_cpwg_baseline/results/golden_TX1_2L.s4p"
OUT = Path(ARGV[2]) if len(ARGV) > 2 else REPO / "projects/dsp_cpwg_baseline/runs/solve_cutout.json"
TAG = ARGV[3] if len(ARGV) > 3 else "TX1_2L"
AEDT_LOG = OUT.with_suffix(".aedt.log")
FREQ_GHZ = 1.0
SOLVE_LIMIT_S = 3600

T0 = time.time()
settings.aedt_log_file = str(AEDT_LOG)


def aedt_errors() -> list[str]:
    if not AEDT_LOG.exists():
        return []
    lines = AEDT_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
    return [ln.strip() for ln in lines if ln.lstrip().startswith("[error]")][-8:]


def main() -> int:
    global S4P
    payload = {"tag": TAG, "project": str(PROJ), "adaptive_freq_ghz": FREQ_GHZ}
    app = None
    try:
        app = Hfss3dLayout(project=str(PROJ), version="2026.1", non_graphical=True,
                           new_desktop=True, close_on_exit=True)
        print("OPENED", round(time.time() - T0, 1), app.port_list, flush=True)
        app["dummy_len"] = "1mm"          # pyaedt 1.10 empty-variable workaround
        payload["validate"] = app.odesign.ValidateCircuit()
        print("VALIDATE", payload["validate"], flush=True)

        existing = {s.name: s for s in app.setups}
        setup = existing.get("LOW") or app.create_setup("LOW")
        setup.update()
        props = setup.props
        props["Frequency"] = f"{FREQ_GHZ}GHz"
        props["MaxDeltaS"] = 0.1
        adaptive = props.get("AdaptiveSettings")
        if not isinstance(adaptive, dict):
            adaptive = deepcopy(HFSS3DLayout_AdaptiveSettings)
        adaptive["SingleFrequencyDataList"]["AdaptiveFrequencyData"] = \
            HFSS3DLayout_AdaptiveFrequencyData(f"{FREQ_GHZ}GHz")
        props["AdaptiveSettings"] = adaptive
        setup.props = props
        setup.update()
        payload["setup_frequency"] = setup.props.get("Frequency")
        payload["adaptive_frequency"] = (
            setup.props["AdaptiveSettings"]["SingleFrequencyDataList"]
            ["AdaptiveFrequencyData"]["AdaptiveFrequency"])
        print("SETUP", payload["setup_frequency"], payload["adaptive_frequency"], flush=True)

        try:
            sweeps = list(app.get_sweeps("LOW"))
        except Exception:  # noqa: BLE001
            sweeps = []
        if "SwLOW" not in sweeps:
            app.create_linear_count_sweep(setup="LOW", unit="GHz", start_frequency=0.05,
                                          stop_frequency=FREQ_GHZ, num_of_freq_points=2,
                                          name="SwLOW", sweep_type="Interpolating")
        print("SWEEPS", list(app.get_sweeps("LOW")), flush=True)

        settled = []

        def worker():
            try:
                settled.append(bool(app.analyze_setup("LOW")))
            except Exception as exc:  # noqa: BLE001
                settled.append(f"{type(exc).__name__}: {exc}"[:200])

        th = threading.Thread(target=worker, daemon=True)
        t_solve = time.time()
        th.start()
        th.join(SOLVE_LIMIT_S)
        payload["solve_s"] = round(time.time() - t_solve, 1)
        payload["analyze"] = settled[0] if settled else False
        payload["timeout"] = th.is_alive()
        payload["aedt_errors"] = aedt_errors()
        print("ANALYZE", payload["analyze"], payload["solve_s"], "timeout", payload["timeout"], flush=True)
        for line in payload["aedt_errors"]:
            print("AEDT", line, flush=True)

        try:
            app.save_project()
        except Exception:
            pass

        if payload["analyze"]:
            # A Touchstone's extension must match its port count or scikit-rf
            # parses a 2-port file as 4-port and dies on the data width.
            n_ports = len(app.port_list)
            if S4P.suffix.lower() != f".s{n_ports}p":
                fixed = S4P.with_suffix(f".s{n_ports}p")
                print(f"NOTE port count is {n_ports}: exporting to {fixed.name} "
                      f"instead of {S4P.name}", flush=True)
                payload["s4p_renamed_from"] = S4P.name
                S4P = fixed
            try:
                payload["export"] = layout_ops.export(app, "LOW", "SwLOW", S4P, attempts=2)
            except Exception as exc:  # noqa: BLE001
                payload["export"] = {"error": f"{type(exc).__name__}: {exc}"[:300]}
            print("EXPORT", json.dumps(payload["export"], ensure_ascii=False)[:400], flush=True)
    finally:
        if app is not None:
            try:
                app.release_desktop(True, True)
            except Exception:
                pass
        payload["wall_s"] = round(time.time() - T0, 1)
        payload["s4p_size"] = S4P.stat().st_size if S4P.exists() else 0
        payload["verdict"] = "PASS" if payload["s4p_size"] > 0 else "FAIL"
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print("DONE " + json.dumps(payload, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
