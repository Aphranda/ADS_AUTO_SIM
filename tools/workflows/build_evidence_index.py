#!/usr/bin/env python3
"""Regenerate docs/dsp_sim/EVIDENCE_INDEX.md from the evidence directories.

The index is the answer to "which numbers are current?": every score.json in
results/ must appear here, with its verdict and key metrics, plus a short
"current conclusions" block that a reader can trust without reading 39 rounds.

Usage:
    python tools/workflows/build_evidence_index.py
"""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RESULTS = REPO / "projects/dsp_cpwg_baseline/results"
RUNS = REPO / "projects/dsp_cpwg_baseline/runs"
RECEIPTS = REPO / "projects/dsp_cpwg_baseline/receipts"
OUT = REPO / "docs/dsp_sim/EVIDENCE_INDEX.md"

CONCLUSIONS = [
    ("100 Ω 差分基线（w=8.5 mil，gap=10.5，50 mm，10 GHz）", "100.63 Ω",
     "`candidates/w8.5_s10.5/score.json`，三闸门 PASS"),
    ("100 Ω 差分基线（w=9.0 mil）", "100.00 Ω", "`candidates/w9_s10.5/score.json`"),
    ("100 Ω 差分基线（w=10 mil，板卡实走宽度）", "99.11 Ω", "`results/d50iso_score.json`"),
    ("短线（20 mm）", "96.03 Ω（偏低 ~4%，launch 主导）", "DSP-T08：仅 ≥35 mm 可用于阻抗结论"),
    ("单端 10 mil（50 mm，20 GHz）", "50.4 Ω", "`results/se_10mil.s2p`（历史，早期端口）"),
    ("损耗（50 mm @10 GHz）", "实测 1.31 dB / 解析 1.27 dB（比值 1.04）", "G7 通过"),
    ("Dk 口径（全波 vs 供应商表）", "Dk=3.07（SE 50 mm 得 50.4 Ω 反证生效）；全波比表高约 5%", "results/board_top_score.json、board_l4_score.json vs TU-933+ 表"),
    ("粗糙度影响（0.8 µm）", "较光滑铜 +0.7 dB @10 GHz", "模型为乐观下界"),
]


def main() -> int:
    scores = sorted(RESULTS.glob("*score*.json"))
    legacy_scores = sorted((RESULTS / "legacy").glob("*score*.json"))
    rows = []
    for sp in scores:
        try:
            data = json.loads(sp.read_text(encoding="utf-8"))
        except Exception:
            continue
        metrics = data.get("metrics") or {}
        rows.append({
            "file": sp.name,
            "candidate": data.get("candidate_id", ""),
            "zdiff": metrics.get("zdiff_mean_ohm"),
            "sdd11": metrics.get("sdd11_worst_db"),
            "sdd21": metrics.get("sdd21_min_db"),
            "ratio": metrics.get("loss_ratio"),
            "verdict": data.get("verdict", ""),
        })

    runs = sorted(RUNS.glob("*.json"))
    receipts = sorted(RECEIPTS.glob("*.receipt.json")) if RECEIPTS.exists() else []

    # Derived index for the historical run records: they predate the log
    # conventions (D-LOG-01 grandfathers them), so instead of rewriting evidence we
    # emit a normalised sidecar giving every record the standard fields.
    import hashlib
    import datetime as _dt

    legacy = []
    for rp in runs:
        try:
            data = json.loads(rp.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            data = {}
        complete = (all(k in data for k in ("schema_version", "kind"))
                    and ("verdict" in data or "status" in data))
        if complete:
            continue
        legacy.append({
            "path": rp.relative_to(REPO).as_posix(),
            "schema_version": data.get("schema_version") or "0.0.0-legacy",
            "kind": data.get("kind") or ("run_record" if isinstance(data, dict) else "unknown"),
            "status": data.get("status") or data.get("verdict") or "unknown",
            "generated_at": _dt.datetime.fromtimestamp(rp.stat().st_mtime).isoformat(timespec="seconds"),
            "sha256": hashlib.sha256(rp.read_bytes()).hexdigest(),
        })
    LEGACY_INDEX = RUNS / "legacy_index.json"
    LEGACY_INDEX.write_text(json.dumps(
        {"schema_version": "0.1.0", "kind": "legacy_run_index",
         "note": "历史运行记录的规范化边车索引；原文件不改（D-LOG-01 祖父级）",
         "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
         "count": len(legacy), "records": legacy},
        ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# 证据索引（自动生成）",
        "",
        "Status: Active",
        "Domain: DSP_SIM / EVIDENCE",
        "Canonical: `docs/dsp_sim/EVIDENCE_INDEX.md`",
        "Related: `docs/dsp_sim/LOG_CONVENTIONS.md`、`docs/dsp_sim/ROUND_INDEX.md`、`docs/dsp_sim/PARAM_MODELING.md`",
        f"Last updated: {__import__('datetime').date.today().isoformat()}",
        "Owner: DSP_SIM",
        "",
        "> 本文件由 `tools/workflows/build_evidence_index.py` 生成；`runs/system_audit.json` 会检查",
        "> `results/` 下的每个 score 是否都在此出现，防止“证据漂移”。",
        "",
        "## 1. 当前可用结论（可直接引用）",
        "",
        "| 结论 | 数值 | 证据 |",
        "|---|---|---|",
    ]
    for name, value, evidence in CONCLUSIONS:
        lines.append(f"| {name} | **{value}** | {evidence} |")
    lines += ["", "## 2. 评分结果（results/）", "",
              "| 文件 | 候选 | Zdiff (Ω) | SDD11 (dB) | SDD21 (dB) | loss_ratio | 判定 |",
              "|---|---|---|---|---|---|---|"]
    for r in rows:
        note = "" if r["ratio"] is not None else " (旧口径，无 G7)"
        lines.append(f"| {r['file']} | {r['candidate']} | {r['zdiff']} | {r['sdd11']} | "
                     f"{r['sdd21']} | {r['ratio']} | {r['verdict']}{note} |")
    lines += ["", f"## 3. 运行记录（runs/，共 {len(runs)} 个）", "",
              "只列最近 10 个；完整列表见目录。", "",
              "| 文件 | 状态 | solve_s |", "|---|---|---|"]
    for rp in runs[-10:]:
        try:
            d = json.loads(rp.read_text(encoding="utf-8"))
        except Exception:
            continue
        lines.append(f"| {rp.name} | {d.get('status') or d.get('verdict')} | "
                     f"{d.get('solve_s') or d.get('wall_s')} |")
    lines += ["", f"## 4. 收口凭证（receipts/，共 {len(receipts)} 个）", "",
              "| 凭证 | 判定 | 复核人 |", "|---|---|---|"]
    for rp in receipts:
        try:
            d = json.loads(rp.read_text(encoding="utf-8"))
        except Exception:
            continue
        lines.append(f"| {rp.name} | {d.get('verdict')} | {d.get('reviewer')} |")
    if legacy_scores:
        lines += ["", "## 4b. 历史评分（results/legacy/，不作为当前结论）", "",
                  "| 文件 | 说明 |", "|---|---|"]
        for lp in legacy_scores:
            lines.append(f"| {lp.name} | G7 之前的口径；保留作追溯 |")
    # 6. workflow index (id / entry / checks / latest verdict)
    try:
        manifest = json.loads((REPO / "config/workflows.json").read_text(encoding="utf-8"))
        lines += ["", "## 6. 工作流索引", "",
                  "| 工作流 | 含义 | 入口 | checks | 最近判定 |", "|---|---|---|---|---|"]
        for wid, wf in manifest.get("workflows", {}).items():
            verdict = "-"
            for rp in sorted(RUNS.glob(f"wf_{wid}_*.json"), key=lambda x: x.stat().st_mtime):
                try:
                    verdict = json.loads(rp.read_text(encoding="utf-8")).get("verdict", "-")
                except Exception:
                    pass
            lines.append(f"| {wid} | {wf.get('title','')} | {wf.get('entry','')} | "
                         f"{len(wf.get('checks') or [])} | {verdict} |")
    except Exception as exc:
        lines += ["", f"workflow index unavailable: {type(exc).__name__}"]

    lines += ["", "## 5. 不再引用的数据", "",
              "- 67 GHz 的 SDD21/SCD21（>30 GHz 受端口模型限制，见 ROUND_17 更正）",
              "- 早期 SE 结果中的损耗数字（当时端口参考错误，见 ROUND_21）",
              "- L 形弯折模型的 Zdiff（几何未连通，见 ROUND_32/33）",
              ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT} ({len(rows)} scores, {len(runs)} runs, {len(receipts)} receipts)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
