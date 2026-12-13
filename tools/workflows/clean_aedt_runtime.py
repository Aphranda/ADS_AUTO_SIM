#!/usr/bin/env python3
"""清理 HFSS/AEDT 运行过程文件（默认 dry-run）。

运行过程文件（`.lock` / `.pyaedt` / `*.aedtresults/`）都是**可重建**的：
- `.lock`/`.pyaedt`：上一次会话的残留，会让下一次 `Project is locked`；
- `*.aedtresults/`：求解结果目录，导出 s4p 之后就没用了（要重出就重解）。

保留白名单：`--keep` 指向的路径（含其下所有 `.aedtresults`）不动；
`--keep-baseline-accepted` 保留 `projects/dsp_cpwg_baseline/baseline/BL_1797086470*`
（`BASELINE.md` 引用的那次 40 GHz 差分口基线）。

用法：
    python tools/workflows/clean_aedt_runtime.py                 # 只看
    python tools/workflows/clean_aedt_runtime.py --apply         # 真删
    python tools/workflows/clean_aedt_runtime.py --apply --scopes locks,simads,baseline
"""
from __future__ import annotations

import argparse
import datetime
import json
import shutil
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
KEEP_BASELINE = "BL_1797086470"
SCOPES = {
    "locks": "残留 .lock / .pyaedt 会话文件",
    "simads": ".simads/ 下的临时工程与结果",
    "baseline": "projects/dsp_cpwg_baseline/baseline/ 里被取代的 BL_*/PP_* 结果",
    "golden": "projects/dsp_cpwg_baseline/golden/ 下的历史结果",
    "rebuild": "projects/Diff_Via_Sim/rebuild/ 下变体的结果目录",
}


def collect(scope: str) -> list[Path]:
    out: list[Path] = []
    if scope == "locks":
        out += [p for p in REPO.rglob("*") if p.suffix in (".lock", ".pyaedt") and p.is_file()]
        out += [p for p in REPO.rglob("*.aedt.lock") if p.is_file()]
    elif scope == "simads":
        out += [p for p in (REPO / ".simads").rglob("*.aedtresults") if p.is_dir()]
    elif scope == "baseline":
        base = REPO / "projects/dsp_cpwg_baseline/baseline"
        for p in base.glob("*.aedtresults"):
            if KEEP_BASELINE not in p.name:
                out.append(p)
    elif scope == "golden":
        out += [p for p in (REPO / "projects/dsp_cpwg_baseline/golden").rglob("*.aedtresults") if p.is_dir()]
    elif scope == "rebuild":
        out += [p for p in (REPO / "projects/Diff_Via_Sim/rebuild").rglob("*.aedtresults") if p.is_dir()]
    return sorted(set(out))


def size_of(p: Path) -> int:
    if p.is_file():
        return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真的删除（默认只看）")
    ap.add_argument("--scopes", default="locks,simads,baseline",
                    help=f"逗号分隔，可选 {list(SCOPES)}")
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)

    report = {"schema_version": "0.1.0", "kind": "aedt_runtime_cleanup",
              "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
              "apply": bool(args.apply), "keep_baseline": KEEP_BASELINE, "scopes": {}}
    total = 0
    for scope in [s.strip() for s in args.scopes.split(",") if s.strip()]:
        items = collect(scope)
        mb = round(sum(size_of(p) for p in items) / 1e6, 1)
        total += mb
        report["scopes"][scope] = {"count": len(items), "MB": mb,
                                   "sample": [p.relative_to(REPO).as_posix() for p in items[:5]]}
        print(f"{scope:9} {len(items):4} items  {mb:8.1f} MB")
        if args.apply:
            for p in items:
                try:
                    shutil.rmtree(p) if p.is_dir() else p.unlink()
                except Exception as exc:  # noqa: BLE001
                    print(f"  ! {p}: {type(exc).__name__} {exc}")
    report["total_MB"] = round(total, 1)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'deleted' if args.apply else 'would free'} {total:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
