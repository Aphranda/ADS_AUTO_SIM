#!/usr/bin/env python3
"""One-off: exercise layout_ops.solve_isolated on a built project."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, r"D:\Work\ADS_AUTO_SIM\src")
import simads.hfss.layout_ops as ops

proj = Path(sys.argv[1])
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 5
s4p = Path(sys.argv[3]) if len(sys.argv) > 3 else proj.with_suffix(".s4p")
out = Path(sys.argv[4]) if len(sys.argv) > 4 else proj.with_suffix(".solve.json")

t0 = time.time()
res = ops.solve_isolated(proj, "BL", "S20", "SwS20", s4p, out, timeout_s=limit)
print("elapsed %.1f s" % (time.time() - t0))
print(json.dumps({k: res.get(k) for k in
                  ("status", "timeout", "wall_s", "limit_s", "solve_s", "s4p", "error")},
                 ensure_ascii=False, indent=2))
