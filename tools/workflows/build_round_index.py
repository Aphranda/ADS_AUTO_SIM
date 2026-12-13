#!/usr/bin/env python3
"""轮次报告索引（ROUND INDEX）：把 130 份散落的 ROUND_* 报告变成可检索的表。

不重写历史报告（D-LOG-01 祖父级豁免），只做**索引化**：
轮次号、类型、标题、一句话结论、引用到的证据文件、是否符合模板。

产出 `docs/dsp_sim/ROUND_INDEX.md`（自动生成，勿手改）。

用法：
    python tools/workflows/build_round_index.py
"""
from __future__ import annotations

import datetime
import json
import re
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
DOCS = REPO / "docs/dsp_sim"
OUT = DOCS / "ROUND_INDEX.md"
HEADER_KEYS = ["Status:", "Domain:", "Canonical:", "Related:", "Last updated:"]
SECTIONS = ["## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6."]
EVIDENCE_RE = re.compile(r"(?:projects/[\w./-]+/)?(?:runs|results)/[\w./-]+\.(?:json|s4p|svg|csv)")


def kind_of(name: str) -> str:
    for k in ("GOLDEN", "PARAM", "SOLVE"):
        if f"_{k}_" in name:
            return k
    return "REPORT"


def one_liner(text: str) -> str:
    """First meaningful sentence after the main heading (the report's point)."""
    lines = [ln.strip() for ln in text.splitlines()]
    started = False
    for ln in lines:
        if ln.startswith("# "):
            started = True
            continue
        if not started:
            continue
        if not ln or ln.startswith(("Status:", "Domain:", "Canonical:", "Related:", "Last updated:",
                                    "Date:", "Author:", "Owner:", ">", "|", "```", "#")):
            continue
        if ln.lower().startswith(("date", "author", "owner", "时间", "作者")):
            continue
        clean = ln.replace("**", "").replace("`", "").strip()
        if len(clean) >= 12:
            return clean[:110]
    return "（无摘要）"


def main() -> int:
    rows = []
    for p in sorted(DOCS.glob("ROUND_*.md")):
        if p.name == OUT.name:
            continue
        m = re.match(r"ROUND_(\d+)_(.+)\.md$", p.name)
        if not m:
            continue
        num = int(m.group(1))
        text = p.read_text(encoding="utf-8", errors="replace")
        title = next((ln[2:].strip() for ln in text.splitlines() if ln.startswith("# ")), p.stem)
        missing_h = [k for k in HEADER_KEYS if k not in text]
        missing_s = [s for s in SECTIONS if s not in text]
        ev = sorted(set(EVIDENCE_RE.findall(text)))
        rows.append({
            "round": num, "kind": kind_of(p.name), "file": p.name, "title": title,
            "summary": one_liner(text), "evidence": ev,
            "conformant": not missing_h and not missing_s,
            "lines": len(text.splitlines()),
        })
    rows.sort(key=lambda r: (r["round"], {"REPORT": 0, "SOLVE": 1, "PARAM": 2, "GOLDEN": 3}[r["kind"]]))

    n_conf = sum(1 for r in rows if r["conformant"])
    by_round = {}
    for r in rows:
        by_round.setdefault(r["round"], []).append(r["file"])

    body = "\n".join(
        f"| {r['round']:02d} | {r['kind']} | `{r['file']}` | {r['title'][:48]} | {r['summary']} | "
        f"{len(r['evidence'])} | {'✅' if r['conformant'] else '⚠️'} |"
        for r in rows
    )
    md = f"""# 轮次报告索引（ROUND INDEX，自动生成）

Status: Active
Domain: DSP_SIM / LOG
Canonical: `docs/dsp_sim/ROUND_INDEX.md`
Related: `docs/dsp_sim/LOG_CONVENTIONS.md`、`docs/REPORT_TEMPLATE.md`、`docs/dsp_sim/EVIDENCE_INDEX.md`
Last updated: {datetime.date.today().isoformat()}
Owner: DSP_SIM

> 由 `tools/workflows/build_round_index.py` 生成，**勿手改**。
> 历史报告按 D-LOG-01 祖父级豁免（不重写），本索引只负责"能查到"。
> 共 **{len(rows)}** 份报告 / **{len(by_round)}** 个轮次；符合模板 **{n_conf}** 份（其余为旧格式）。
> 结论以 `PARAM_MODELING.md` 与 `EVIDENCE_INDEX.md` 为准，本表只做导航。

## 1. 全部报告

| 轮 | 类型 | 文件 | 标题 | 一句话结论 | 证据数 | 模板 |
|---|---|---|---|---|---|---|
{body}

## 2. 每轮文件

| 轮 | 文件 |
|---|---|
""" + "\n".join(f"| {k:02d} | " + " · ".join(f"`{f}`" for f in v) + " |"
                for k, v in sorted(by_round.items())) + """

## 3. 使用规则

1. 新轮次**只写** `ROUND_<NN>_REPORT.md`（一个轮次一份主报告），专项证据放 `results/`/`runs/`；
2. 主报告必须符合 `REPORT_TEMPLATE.md`（头部 5 键 + §1–§6），否则 W13 日志门 FAIL；
3. 新增报告后重跑本工具，索引自动更新（不要手编这张表）。
"""
    OUT.write_text(md, encoding="utf-8")
    print(json.dumps({"wrote": str(OUT), "reports": len(rows), "rounds": len(by_round),
                      "conformant": n_conf}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
