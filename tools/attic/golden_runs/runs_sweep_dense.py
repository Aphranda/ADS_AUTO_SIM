#!/usr/bin/env python3
"""Re-solve TX1_4p with a DENSE sweep and export, reusing the existing adaptive mesh.

Why: the exported s4p has only 2 frequency points (0.05 and 1 GHz) because the
original run asked for `points=2`. Mixing 50 MHz and 1 GHz in one "interpolating"
sweep is not a measurement of a 23.4 mm line - SDD11 reads -36.5 dB at 50 MHz
(Zdiff 99.8 ohm) and -13.9 dB at 1 GHz (68 ohm), and the scorer's TDR window comes
out as 0.039-0.118 ns, which cannot cover a 23.4 mm line.

The adaptive frequency stays at 1 GHz and the setup keeps the same mesh, so AEDT
should reuse the adaptive solution and only solve the sweep frequencies.

Usage: python runs_sweep_dense.py [aedb] [fmax_ghz] [points] [s4p]
"""
import sys
import threading
import time
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Hfss3dLayout, settings  # noqa: E402
from simads.hfss import layout_ops  # noqa: E402

ARGV = sys.argv[1:]
PROJ = Path(ARGV[0]) if ARGV else REPO / "projects/dsp_cpwg_baseline/golden/run/cutout/TX1_4p.aedb"
FMAX = float(ARGV[1]) if len(ARGV) > 1 else 3.0
POINTS = int(ARGV[2]) if len(ARGV) > 2 else 9
S4P = Path(ARGV[3]) if len(ARGV) > 3 else REPO / "projects/dsp_cpwg_baseline/results/golden_TX1_4p_dense.s4p"
SWEEP = "SwDENSE"
LOG = REPO / "projects/dsp_cpwg_baseline/runs/sweep_dense.aedt.log"

settings.aedt_log_file = str(LOG)
T0 = time.time()
app = Hfss3dLayout(project=str(PROJ), version="2026.1", non_graphical=True,
                   new_desktop=True, close_on_exit=True)
try:
    print("ports:", app.port_list, flush=True)
    setup = {s.name: s for s in app.setups}["LOW"]
    sweeps = list(app.get_sweeps("LOW"))
    print("existing sweeps:", sweeps, flush=True)
    if SWEEP not in sweeps:
        app.create_linear_count_sweep(setup="LOW", unit="GHz", start_frequency=0.05,
                                      stop_frequency=FMAX, num_of_freq_points=POINTS,
                                      name=SWEEP, sweep_type="Interpolating")
    print("sweeps now:", list(app.get_sweeps("LOW")), flush=True)

    box = {}

    def worker():
        try:
            box["ok"] = bool(app.analyze_setup("LOW"))
        except Exception as exc:  # noqa: BLE001
            box["err"] = f"{type(exc).__name__}: {exc}"[:300]

    th = threading.Thread(target=worker, daemon=True)
    t_solve = time.time()
    th.start()
    th.join(7200)
    print("ANALYZE", box, "timeout", th.is_alive(), round(time.time() - t_solve, 1), flush=True)
    print("solved in", round(time.time() - T0, 1), "s", flush=True)

    try:
        app.save_project()
    except Exception:
        pass
    result = layout_ops.export(app, "LOW", SWEEP, S4P, attempts=2)
    print("EXPORT", result, flush=True)
finally:
    try:
        app.release_desktop(True, True)
    except Exception:
        pass
print("done", round(time.time() - T0, 1), "s", flush=True)
