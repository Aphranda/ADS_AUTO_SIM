#!/usr/bin/env python3
"""M1 pre-flight for the diff_cpwg_tlf50 sub-project: no AEDT licence used.

Checks the Python/pyaedt toolchain, the AEDT executable, the connector inputs
(SHA256) and the expected dimensions, then writes evidence/M1/preflight.json.

pyaedt is version sensitive: AEDT 2026.1 (v261) needs pyaedt >= 1.8, otherwise
the client reports "AEDT is not installed on your system".
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONNECTOR = REPO / "config/connectors/TLF50-001.json"
EVIDENCE = REPO / "projects/diff_cpwg_tlf50/evidence/M1"
AEDT_CANDIDATES = [
    r"D:\Hardware\ANSYS\ANSYS Inc\v261\AnsysEM\ansysedt.exe",
    r"D:\Hardware\ANAYS\ANSYS Inc\v261\AnsysEM\ansysedt.exe",
]
MIN_PYAEDT = (1, 8)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_aedt():
    for p in AEDT_CANDIDATES:
        if os.path.isfile(p):
            return p
    return None


def vtuple(text: str):
    nums = re.findall(r"\d+", text)
    return tuple(int(n) for n in nums[:3]) if nums else (0,)


def main() -> int:
    checks = []

    def add(name, ok, detail, level="fail"):
        checks.append({"check": name, "ok": bool(ok), "detail": str(detail), "level": level})

    add("python", True, f"{platform.python_version()} @ {sys.executable}")
    for mod in ("numpy", "yaml", "psutil"):
        try:
            m = __import__(mod)
            add(f"pkg:{mod}", True, getattr(m, "__version__", "ok"))
        except Exception as exc:
            add(f"pkg:{mod}", False, exc)

    ver = None
    try:
        import ansys.aedt.core as aedt
        ver = aedt.__version__
        ok = vtuple(ver) >= MIN_PYAEDT
        add("pkg:pyaedt", ok, f"{ver} (>=1.8 required for AEDT 2026.1)",
            level="fail" if not ok else "fail")
    except Exception as exc:
        add("pkg:pyaedt", False, f"{exc.__class__.__name__}: {exc}")

    exe = find_aedt()
    if exe:
        add("aedt_exe", True, exe)
        m = re.search(r"v(\d)(\d)(\d)", exe)
        add("aedt_version", True, f"{m.group(1)}{m.group(2)}.{m.group(3)}" if m else "unknown")
    else:
        add("aedt_exe", False, "ansysedt.exe not found")

    profile = json.loads(CONNECTOR.read_text(encoding="utf-8"))
    base = REPO.parent / "TLF50-001"
    files = {
        "step": base / "TLF50-001/TLF50-001 Simulation Model/TLF50-001 Simulation Model.stp",
        "outline": base / "TLF50-001_Outline.pdf",
        "spec": base / "TLF50-001/Layout_800-050-10509 TLF50-001 Series Specification RevA.pdf",
    }
    inputs = {}
    for key, path in files.items():
        if path.is_file():
            inputs[key] = {"path": str(path), "sha256": sha256(path), "bytes": path.stat().st_size}
            add(f"file:{key}", True, f"{path.name} ({path.stat().st_size} B)")
        else:
            add(f"file:{key}", False, str(path))

    dims = profile["dimensions_mm"]
    add("expected:body_od", True, dims["body_od"]["mm"])
    add("expected:ring_od", True, dims["grounding_ring_od"]["mm"])

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    hard_fail = [c for c in checks if not c["ok"] and c["level"] == "fail"]
    payload = {
        "schema_version": "0.1.0",
        "gate": "M1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "host": platform.node(),
        "checks": checks,
        "inputs": inputs,
        "expected_mm": {"body_od": dims["body_od"]["mm"],
                        "overall_length": dims["overall_length"]["mm"],
                        "ring_od": dims["grounding_ring_od"]["mm"],
                        "ring_id": dims["grounding_ring_id"]["mm"]},
        "verdict": "PASS" if not hard_fail else "FAIL",
    }
    out = EVIDENCE / "preflight.json"
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"{'check':22} {'ok':3} detail")
    print("-" * 80)
    for c in checks:
        print(f"{c['check']:22} {'OK ' if c['ok'] else '!! '} {c['detail'][:56]}")
    print("-" * 80)
    print(f"verdict: {payload['verdict']}   receipt: {out}")
    return 0 if not hard_fail else 2


if __name__ == "__main__":
    raise SystemExit(main())
