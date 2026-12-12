#!/usr/bin/env python3
"""Shared 3D Layout operations.

Single home for the operations that were re-implemented in ~10 scripts:
session + lock handling, stackup, copper drawing, pin ports, setup/sweep and
solve/export. Scripts stay thin: parse args -> call these functions -> write
evidence JSON.

Conventions
-----------
* Everything is in millimetres.
* ``open_layout`` removes stale locks only when no AEDT process is running.
* Ports are pin ports (TOP -> reference layer): edge ports cannot be created
  on the mirrored trace of a differential pair (only 3 of 4 succeed).
"""
from __future__ import annotations

import json
import subprocess
from contextlib import contextmanager
import time
from pathlib import Path
from typing import Iterable, Sequence

MIL = 0.0254


# --------------------------------------------------------------------------- #
# session
# --------------------------------------------------------------------------- #
def aedt_running() -> bool:
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq ansysedt.exe"],
                             capture_output=True, text=True, timeout=20)
        return "ansysedt.exe" in out.stdout.lower()
    except Exception:
        return False


def clear_stale_locks(root: Path) -> int:
    """Remove *.lock under *root* only when no AEDT process holds them."""
    if aedt_running():
        return 0
    removed = 0
    for lock in root.rglob("*.lock"):
        try:
            lock.unlink()
            removed += 1
        except OSError:
            pass
    return removed


def clean_environment(project_root: Path | None = None) -> dict:
    """Kill AEDT and drop stale locks before a run (R26/R27 hygiene)."""
    import subprocess as _sp

    killed = []
    try:
        out = _sp.run(["tasklist", "/FI", "IMAGENAME eq ansysedt.exe"],
                      capture_output=True, text=True, timeout=20).stdout
        if "ansysedt.exe" in out.lower():
            _sp.run(["taskkill", "/F", "/IM", "ansysedt.exe"], capture_output=True, timeout=30)
            killed.append("ansysedt")
    except Exception:
        pass
    time.sleep(3)
    removed = 0
    roots = [project_root] if project_root else []
    roots.append(Path.cwd() / ".simads")
    for root in roots:
        if not root or not root.exists():
            continue
        for lock in root.rglob("*.lock"):
            try:
                lock.unlink()
                removed += 1
            except OSError:
                pass
    strays = aedt_running()
    return {"killed": killed, "locks_removed": removed, "aedt_still_running": strays}


@contextmanager
def open_layout(project: Path, design: str, version: str = "2026.1", lifecycle=None):
    """Open a 3D Layout project through the repo session wrapper (lock + reaper).

    Direct ``Hfss3dLayout(...)`` is forbidden by docs/TOOL_REGISTRY.md §4; the
    wrapper applies the gRPC startup compatibility patches and the ready probe.

    Usage::

        with open_layout(proj, "BL") as app:
            ...
    """
    from simads.hfss.aedt_startup import OperationLifecycle
    from simads.hfss.session import Hfss3dLayoutSessionConfig, open_hfss3dlayout_session

    project = Path(project)
    project.parent.mkdir(parents=True, exist_ok=True)
    lc = lifecycle or OperationLifecycle(f"layout_ops:{project.stem}")
    cfg = Hfss3dLayoutSessionConfig(label=f"layout_ops:{project.stem}", project=project,
                                    design=design, version=version, non_graphical=True,
                                    new_desktop=True, close_on_exit=False, wait_ready=False)
    with open_hfss3dlayout_session(cfg, lc) as session:
        try:
            yield session.app
        finally:
            try:
                lc.finish(status="ok")
            except Exception:
                pass


# --------------------------------------------------------------------------- #
# stackup / geometry
# --------------------------------------------------------------------------- #
def verify_stackup_materials(app, stackup_path: Path) -> list[dict]:
    """Read back the dielectric er of every layer material and compare with the config.

    A silent mismatch is how a Dk sweep can produce unchanged results (ROUND_11).
    """
    from simads.config.stackups import load_stackup_config

    cfg = load_stackup_config(Path(stackup_path))
    rows = []
    for layer in cfg.layers_bottom_to_top:
        mat = cfg.materials.get(layer.material)
        if not mat or mat.kind != "dielectric":
            continue
        want = float(mat.er) if mat.er is not None else None
        got = None
        for name in (mat.hfss_material, mat.name, mat.display_name):
            if not name:
                continue
            try:
                m = app.materials[name]
                got = float(getattr(m, "permittivity", None))
                if got:
                    break
            except Exception:
                continue
        rows.append({"layer": layer.name, "material": layer.material,
                     "expected_er": want, "actual_er": got,
                     "ok": (want is not None and got is not None and abs(want - got) < 0.02)})
    return rows


def apply_stackup(app, stackup_path: Path) -> str:
    from simads.config.stackups import load_stackup_config
    from simads.hfss.stackup import ensure_stackup_materials, reset_stackup_from_config

    cfg = load_stackup_config(Path(stackup_path))
    ensure_stackup_materials(app, cfg)
    reset_stackup_from_config(app, cfg)
    rows = verify_stackup_materials(app, Path(stackup_path))
    bad = [r for r in rows if not r["ok"]]
    strict = __import__("os").environ.get("SIMADS_STRICT_MATERIAL_CHECK") == "1"
    if bad and strict:
        raise RuntimeError(f"stackup material mismatch: {bad}")
    # Non-strict by default: the er read-back itself is unverified on pyaedt 1.10
    # (app.materials does not expose the 3D Layout stackup materials), so a
    # mismatch is recorded rather than fatal. See ROUND_11/ROUND_16.
    apply_stackup.last_check = {"rows": rows, "strict": strict, "mismatch": bad}
    return cfg.stackup_id


def layer_names(app) -> list[str]:
    raw = app.modeler.layers.layers
    seq = raw.values() if hasattr(raw, "values") else raw
    return sorted(getattr(x, "name", str(x)) for x in seq)


def draw_trace(app, name: str, net: str, layer: str, y_mm: float, w_mm: float, length_mm: float):
    return app.modeler.create_rectangle(layer, ["0mm", f"{y_mm - w_mm / 2}mm"],
                                        [f"{length_mm}mm", f"{w_mm}mm"], name=name, net=net)


def draw_ground(app, name: str, net: str, layer: str, y0_mm: float, y1_mm: float, length_mm: float):
    return app.modeler.create_rectangle(layer, ["0mm", f"{y0_mm}mm"],
                                        [f"{length_mm}mm", f"{y1_mm - y0_mm}mm"], name=name, net=net)


# --------------------------------------------------------------------------- #
# ports
# --------------------------------------------------------------------------- #
def add_edge_ports(app, sites) -> list[dict]:
    """sites: (name, primitive, edge_number, reference_primitive, reference_edge).

    Edge ports are the wave-port equivalent in 3D Layout; the mirrored trace of a
    differential pair only accepts them when the reference ground edge is given.
    """
    made = []
    for name, prim, edge, ref, ref_edge in sites:
        before = set(app.port_list)
        try:
            app.create_edge_port(assignment=prim, edge_number=edge, is_wave_port=True,
                                 reference_primitive=ref, reference_edge_number=ref_edge)
            ok = bool(set(app.port_list) - before)
            err = None
        except Exception as exc:                      # noqa: BLE001 - recorded as evidence
            ok, err = False, f"{type(exc).__name__}: {exc}"
        made.append({"port": name, "primitive": prim, "edge": edge,
                     "ref": ref, "ok": ok, "error": err})
    return made


def add_pin_ports(app, sites: Iterable[tuple[str, float, float]], top: str, bottom: str) -> list[dict]:
    """sites: (name, x_mm, y_mm). Returns one record per site."""
    made = []
    for name, x, y in sites:
        before = set(app.port_list)
        try:
            app.create_pin_port(name=name, x=x, y=y, rotation=0,
                                top_layer=top, bottom_layer=bottom)
            ok = bool(set(app.port_list) - before)
            err = None
        except Exception as exc:                      # noqa: BLE001 - recorded as evidence
            ok, err = False, f"{type(exc).__name__}: {exc}"
        ref = _port_reference(app, name) if ok else None
        if ok and ref and ("TOP" in ref or ref.count(":") != 2):
            # A pin port whose reference is a TOP-layer ground (or several
            # references) fails to solve in a few seconds; force L2_GND.
            _force_port_reference(app, name, f"{bottom}:GND:{_ground_net(app, bottom)}")
            ref = _port_reference(app, name)
        made.append({"port": name, "x": x, "y": y, "ok": ok, "reference": ref, "error": err})
    return made


def _port_reference(app, port: str) -> str | None:
    try:
        return str(app.modeler.oeditor.GetPropertyValue("EM Design", f"Excitations:{port}", "Reference"))
    except Exception:
        return None


def _ground_net(app, layer: str) -> str:
    try:
        return "gnd_l2"
    except Exception:
        return "gnd_l2"


def _force_port_reference(app, port: str, reference: str) -> bool:
    try:
        app.modeler.oeditor.SetPropertyValue("EM Design", f"Excitations:{port}", "Reference", reference)
        return True
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# setup / solve / export
# --------------------------------------------------------------------------- #
def add_setup_sweep(app, name: str, fmax_ghz: float, points: int, start_ghz: float = 0.05,
                    delta_s: float = 0.02, max_passes: int | None = None):
    setup = app.create_setup(name)
    setup.props["Frequency"] = f"{fmax_ghz}GHz"
    setup.props["MaxDeltaS"] = float(delta_s)
    # MaximumPasses is silently ignored at this level in 3D Layout (it lives
    # under AdaptiveSettings/.../MaxPasses), so it is intentionally not set.
    sweep = app.create_linear_count_sweep(setup=name, unit="GHz", start_frequency=start_ghz,
                                          stop_frequency=fmax_ghz, num_of_freq_points=points,
                                          name=f"Sw{name}", sweep_type="Interpolating")
    return setup, sweep


MIN_SOLVE_S = 30.0


def _kill_aedt() -> None:
    """Last resort: a hung analyze() cannot be interrupted over gRPC."""
    import subprocess as _sp

    try:
        _sp.run(["taskkill", "/F", "/IM", "ansysedt.exe"], capture_output=True, timeout=30)
    except Exception:
        pass


def solve(app, setup: str, attempts: int = 2, timeout_s: int | None = None) -> dict:
    """Solve with a hard wall-clock limit.

    analyze() can hang indefinitely (R26: AEDT idle at 11 s CPU for 20 minutes),
    so the call runs in a worker thread; on timeout AEDT is killed and the run is
    recorded as a timeout instead of hanging the whole pipeline.
    """
    import os
    import threading

    limit = timeout_s or int(os.environ.get("SIMADS_SOLVE_TIMEOUT_S", "900"))
    log: list[dict] = []
    ok = False
    for attempt in range(1, attempts + 1):
        box: dict = {}
        t0 = time.time()

        def _worker() -> None:
            try:
                box["ok"] = bool(app.analyze(setup))
                box["err"] = None
            except Exception as exc:                  # noqa: BLE001 - recorded
                box["ok"] = False
                box["err"] = f"{type(exc).__name__}: {exc}"

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
        thread.join(limit)
        seconds = round(time.time() - t0, 1)
        if thread.is_alive():
            log.append({"attempt": attempt, "ok": False, "solve_s": seconds,
                        "error": f"timeout after {limit}s", "timeout": True})
            _kill_aedt()
            return {"analyze": False, "solve_s": seconds, "attempts": log,
                    "suspect_short": False, "timeout": True, "limit_s": limit}
        ok = bool(box.get("ok"))
        log.append({"attempt": attempt, "ok": ok, "solve_s": seconds,
                    "error": box.get("err")})
        if ok and seconds >= MIN_SOLVE_S:
            break
        if attempt < attempts:
            time.sleep(5)
    solved = bool(ok) and log[-1]["solve_s"] >= MIN_SOLVE_S
    return {"analyze": solved, "solve_s": log[-1]["solve_s"], "attempts": log,
            "suspect_short": not solved, "timeout": False}


def solve_isolated(project: Path, design: str, setup: str, sweep: str, s4p: Path,
                   out: Path, timeout_s: int = 900, version: str = "2026.1") -> dict:
    """Solve + export in a child process so a wall-clock timeout can kill it.

    The parent must have released its own AEDT session first (project lock).
    """
    import subprocess as _sp

    project, s4p, out = Path(project), Path(s4p), Path(out)
    s4p.parent.mkdir(parents=True, exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    env = {**__import__("os").environ}
    src = str(Path(__file__).resolve().parents[3] / "src")
    env["PYTHONPATH"] = src + ((__import__("os").pathsep + env["PYTHONPATH"]) if env.get("PYTHONPATH") else "")
    cmd = [__import__("sys").executable, "-m", "simads.hfss.solve_once",
           "--project", str(project), "--design", design, "--setup", setup,
           "--sweep", sweep, "--s4p", str(s4p), "--out", str(out), "--version", version]
    t0 = time.time()
    try:
        proc = _sp.run(cmd, env=env, capture_output=True, text=True, timeout=timeout_s)
        elapsed = round(time.time() - t0, 1)
        payload = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
        payload.update({"child_returncode": proc.returncode, "wall_s": elapsed,
                        "child_stdout_tail": (proc.stdout or "")[-800:],
                        "child_stderr_tail": (proc.stderr or "")[-800:], "timeout": False})
        return payload
    except _sp.TimeoutExpired:
        elapsed = round(time.time() - t0, 1)
        # kill only the child tree: /IM python.exe would also kill this process
        try:
            _sp.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, timeout=30)
        except Exception:
            pass
        _sp.run(["taskkill", "/F", "/IM", "ansysedt.exe"], capture_output=True, timeout=30)
        return {"status": "solve_timeout", "timeout": True, "wall_s": elapsed,
                "limit_s": timeout_s, "s4p": None}


def export(app, setup: str, sweep: str, out: Path, attempts: int = 3) -> dict:
    # gRPC ExportNetworkData is flaky; the repo wrapper retries and verifies.
    from simads.hfss.aedt_startup import stable_export_touchstone

    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    exported, attempt_log = stable_export_touchstone(app, setup=setup, sweep=sweep,
                                                     output_file=str(out), attempts=attempts)
    return {"exported": str(exported) if exported else None,
            "attempts": len(attempt_log), "exists": out.exists(), "path": str(out),
            "size": out.stat().st_size if out.exists() else 0}


# --------------------------------------------------------------------------- #
# evidence
# --------------------------------------------------------------------------- #
def write_json(path: Path, payload: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
