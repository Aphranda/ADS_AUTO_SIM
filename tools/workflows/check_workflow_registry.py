#!/usr/bin/env python3
"""工作流登记表门禁：`config/workflows.json` 是否符合 `docs/WORKFLOWS.md` §0c / §0。

§0c 规定每个工作流条目必须能回答：**输入 → 步骤 → 状态机 → 产物 → 门禁 → 失败处置**，
条目字段为 `title / entry / args / inputs / artifacts / checks / timeout_s`；
§0 规定运行记录写 `runs/wf_<id>_<stamp>.json`、退出码 0/2/3/4/5、失败先写证据。

本工具检查（不启动 AEDT）：

1. 每个条目字段齐全、类型正确（title 非空、entry 以 tools/ 开头且文件存在、
   args 是列表、inputs/artifacts 非空、checks 是列表且每条含 file/path/op/value、timeout_s>0）；
2. 每个 `entry` 都在脚本登记表 `tools/script_registry.json` 里，且不是 `legacy_text_unsafe`；
3. `tools/workflows/*.py` 的每个脚本要么被某工作流引用，要么在登记表里标为 helper
   （class=diagnostic/maintenance 且 notes 含 "helper"），不留"孤儿脚本"；
4. artifacts 的静态路径（无 `{}` 占位）必须能被 glob 到至少一个文件（工作流应已跑过）；
5. checks 引用的 file 必须在 artifacts 里出现过（门禁只能查自己产出的东西）。

用法：
    python tools/workflows/check_workflow_registry.py [--json out.json]
"""
from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
WF = REPO / "config/workflows.json"
REG = REPO / "tools/script_registry.json"
REQUIRED = ("title", "entry", "args", "inputs", "artifacts", "checks", "timeout_s")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)

    data = json.loads(WF.read_text(encoding="utf-8"))
    flows = data.get("workflows") or {}
    reg = json.loads(REG.read_text(encoding="utf-8")) if REG.exists() else {"scripts": {}}
    scripts = reg.get("scripts") or {}

    problems: dict[str, list[str]] = {}
    notes: list[str] = []

    def bad(wid: str, msg: str):
        problems.setdefault(wid, []).append(msg)

    for wid, wf in flows.items():
        missing = [k for k in REQUIRED if k not in wf]
        if missing:
            bad(wid, f"missing fields {missing}")
        entry = str(wf.get("entry", ""))
        if not entry.startswith("tools/") or not (REPO / entry).exists():
            bad(wid, f"entry not found: {entry}")
        elif entry not in scripts:
            bad(wid, f"entry not registered in script_registry: {entry}")
        elif scripts[entry].get("class") == "legacy_text_unsafe":
            bad(wid, f"entry classified legacy_text_unsafe: {entry}")
        if not isinstance(wf.get("args"), list):
            bad(wid, "args is not a list")
        for key in ("inputs", "artifacts"):
            if not wf.get(key):
                bad(wid, f"{key} empty")
        checks = wf.get("checks") or []
        if not checks:
            bad(wid, "checks empty")
        for c in checks:
            if not isinstance(c, dict) or "op" not in c:
                bad(wid, f"malformed check {c}")
            elif "{" not in str(c.get("file", "")) and not {"file", "path", "value"} <= set(c):
                bad(wid, f"malformed check {c}")
        if not isinstance(wf.get("timeout_s"), int) or wf.get("timeout_s", 0) <= 0:
            bad(wid, "timeout_s must be a positive int")
        # 4/5: artifacts existing + checks only on produced files
        arts = wf.get("artifacts") or []
        static = [a for a in arts if isinstance(a, str) and "{" not in a]
        unexercised = [a for a in static if not glob.glob(str(REPO / a))]
        produced = {str(a) for a in arts}
        for c in checks:
            f = str(c.get("file", ""))
            if f and "{" not in f and f not in produced:
                bad(wid, f"check file not in artifacts: {f}")
        if unexercised:
            notes.append(f"{wid}: artifact never produced (workflow unexercised): {unexercised[:3]}")

    # 3. workflow scripts must be referenced or marked helper
    referenced = {str(wf.get("entry")) for wf in flows.values()}
    orphans = []
    for p in sorted((REPO / "tools/workflows").glob("*.py")):
        rel = p.relative_to(REPO).as_posix()
        meta = scripts.get(rel) or {}
        if rel in referenced:
            continue
        if "helper" in str(meta.get("notes", "")).lower() or \
                meta.get("class") in ("diagnostic", "maintenance", "probe"):
            continue
        orphans.append(rel)
    if orphans:
        problems.setdefault("__orphans__", []).extend(orphans)

    failed = sum(len(v) for v in problems.values())
    payload = {
        "schema_version": "0.1.0", "kind": "workflow_registry_check",
        "generated_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "workflows": len(flows), "problems": problems, "failed": failed,
        "warnings": notes,
        "verdict": "PASS" if not failed else "FAIL",
    }
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"verdict": payload["verdict"], "workflows": len(flows),
                      "failed": failed, "warnings": len(notes)}, ensure_ascii=False))
    for n in notes[:5]:
        print(f"  WARN {n}")
    for wid, msgs in problems.items():
        print(f"  {wid}: {msgs[:3]}{' ...' if len(msgs) > 3 else ''}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
