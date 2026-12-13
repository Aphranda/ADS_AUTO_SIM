#!/usr/bin/env python3
"""脚本登记表门禁（全仓 `tools/**/*.py`）。

规范见 `docs/arch/PYTHON_SCRIPT_MANAGEMENT.md`：新脚本必须先登记
（class / runtime / production_allowed），否则不算可用。

登记表：`tools/script_registry.json`
    {"schema_version": "...", "classes": {...}, "scripts": {"tools/x/y.py": {...}}}

用法：
    python tools/workflows/check_script_registry.py            # 校验（门禁用）
    python tools/workflows/check_script_registry.py --emit     # 把缺失脚本按启发式补进登记表
    python tools/workflows/check_script_registry.py --json out.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
REGISTRY = REPO / "tools/script_registry.json"

CLASSES = {
    "production": "Supported entry points for normal workflows (build/solve/score/export).",
    "diagnostic": "Read-only inspection, plotting, auditing.",
    "probe": "API discovery / experiments. Do not call from production workflows.",
    "maintenance": "Focused one-off project maintenance, requires explicit operator intent.",
    "legacy_text_unsafe": "Legacy text-editing scripts; kept for audit only.",
}


def heuristic(rel: str) -> dict:
    """Default classification by path and name; --emit writes this and a human fixes it."""
    name = Path(rel).name
    parts = Path(rel).parts
    sub = parts[1] if len(parts) > 2 else ""
    runtime = "host"
    if "pyaedt" in rel or sub == "hfss" or name.startswith(("build_", "solve_", "run_", "smoke_")):
        runtime = "host/pyaedt" if sub == "hfss" else runtime
    if sub == "ads" or name.startswith("ads_"):
        runtime = "ads"
    if name.startswith(("check_", "audit_", "plot_", "render_", "inspect_", "summarize_")):
        cls = "diagnostic"
    elif name.startswith(("probe_", "try_", "scan_", "explore_")):
        cls = "probe"
    elif name.startswith(("make_", "patch_", "delete_", "replace_", "prune_", "rename_")):
        cls = "maintenance"
    else:
        cls = "production"
    if "text" in name and name.startswith(("patch_", "rename_")):
        cls = "legacy_text_unsafe"
    return {"class": cls, "runtime": runtime,
            "production_allowed": cls == "production",
            "notes": "auto-classified by check_script_registry --emit; review before use"}


def on_disk() -> list[str]:
    return sorted(p.relative_to(REPO).as_posix() for p in (REPO / "tools").rglob("*.py"))


def load_registry() -> dict:
    if REGISTRY.exists():
        return json.loads(REGISTRY.read_text(encoding="utf-8"))
    return {"schema_version": "0.1.0", "classes": CLASSES, "scripts": {}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--emit", action="store_true", help="add missing scripts with heuristic classes")
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)

    reg = load_registry()
    reg.setdefault("classes", CLASSES)
    scripts = reg.setdefault("scripts", {})
    disk = on_disk()
    missing = [p for p in disk if p not in scripts]
    stale = [p for p in scripts if p not in disk]

    if args.emit and missing:
        for rel in missing:
            scripts[rel] = heuristic(rel)
        REGISTRY.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    bad_values = [p for p, v in scripts.items()
                  if v.get("class") not in CLASSES or "runtime" not in v
                  or "production_allowed" not in v]
    unknown_class = [p for p, v in scripts.items() if v.get("class") not in CLASSES]

    # root policy: tools/ root is for cross-domain CLIs only.
    #  - no round-era candidate generators (they belong in attic/ or an optimizer config)
    #  - every root script must carry a module docstring
    import re as _re
    round_era = _re.compile(r"^(make_.*_r\d+|make_.*round)")
    root_bad, root_nodoc = [], []
    for rel in disk:
        if rel.count("/") != 1 or not rel.startswith("tools/"):
            continue
        name = Path(rel).name
        if round_era.match(name):
            root_bad.append(rel)
        try:
            import ast
            # a UTF-8 BOM makes ast.parse fail ("invalid non-printable character
            # U+FEFF") even though the file runs fine under CPython's tokenizer
            src = (REPO / rel).read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
            tree = ast.parse(src)
            if not ast.get_docstring(tree):
                root_nodoc.append(rel)
        except Exception:  # noqa: BLE001
            root_nodoc.append(rel)

    # repo root policy: no loose *.py at the repository root - scripts live under
    # tools/ (or src/). The 2026-12-12 golden-model probes sat there for a day and
    # were invisible to every registry check.
    repo_root_py = sorted(p.name for p in REPO.glob("*.py"))

    failed = bool(missing or stale or unknown_class)
    failed = failed or bool(root_bad) or bool(root_nodoc)
    failed = failed or bool(repo_root_py)
    payload = {
        "schema_version": "0.1.0", "kind": "script_registry_check",
        "generated_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "checked": len(disk), "registered": len(scripts),
        "unregistered": missing, "stale": stale, "bad_values": bad_values,
        "root_round_era": root_bad, "root_missing_docstring": root_nodoc,
        "repo_root_scripts": repo_root_py,
        "verdict": "PASS" if not failed else "FAIL",
        "failed": (len(missing) + len(stale) + len(unknown_class)
                   + len(root_bad) + len(root_nodoc) + len(repo_root_py)),
    }
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("verdict", "checked", "registered",
                                              "failed")}, ensure_ascii=False))
    if missing:
        print(f"  unregistered ({len(missing)}): {missing[:5]}")
    if stale:
        print(f"  stale ({len(stale)}): {stale[:5]}")
    if root_bad:
        print(f"  round-era script at tools/ root ({len(root_bad)}): {root_bad[:5]}")
    if root_nodoc:
        print(f"  root script without docstring ({len(root_nodoc)}): {root_nodoc[:5]}")
    if repo_root_py:
        print(f"  script at repo root ({len(repo_root_py)}): {repo_root_py[:5]}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
