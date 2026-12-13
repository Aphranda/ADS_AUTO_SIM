#!/usr/bin/env python3
"""生成 `tools/README.md`：脚本地图（根目录只放跨域 CLI，领域脚本进子目录，退役进 attic）。

数据来源：`tools/script_registry.json` + 各脚本 docstring 首行。
不改任何脚本，只读。

用法：
    python tools/workflows/build_tools_index.py
"""
from __future__ import annotations

import ast
import datetime
import json
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
REG = REPO / "tools/script_registry.json"
OUT = REPO / "tools/README.md"

DIRS = [
    ("tools/hfss/", "HFSS/AEDT：建模、求解、导出、端口、探针", "`build_diff_via_channel.py`、`solve_param_channel.py`"),
    ("tools/layout/", "版图生成与校验（layout JSON / DXF / SVG）", "`generate_*_layout.py`、`check_layout_contract.py`"),
    ("tools/extract/", "从板卡/EDB/JSON 提取参数", "`extract_lane_params.py`、`trace_centerline.py`"),
    ("tools/workflows/", "工作流入口与门禁（W0–W15）", "`check_all.py`、`run_param_channel.py`"),
    ("tools/contracts/", "输入契约检查", "`check_contracts.py`"),
    ("tools/reports/", "报告资产", "`build_report_manifest.py`"),
    ("tools/ads/", "ADS 侧脚本（运行时 ads）", "`ads_import_dxf_add_ports.py`"),
    ("tools/attic/", "**退役**：一次性/项目专用脚本，只读留档", "`freeze_i7_fr4_baselines.py`"),
]


def docstring_first_line(path: Path) -> str:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        doc = ast.get_docstring(tree) or ""
        return doc.strip().splitlines()[0][:90] if doc.strip() else "（无 docstring）"
    except Exception:
        return "（无法解析）"


def main() -> int:
    reg = json.loads(REG.read_text(encoding="utf-8"))
    scripts = reg.get("scripts") or {}
    all_py = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "tools").rglob("*.py"))
    root = [p for p in all_py if p.count("/") == 1]
    attic = [p for p in all_py if p.startswith("tools/attic/")]
    sub = [p for p in all_py if p.count("/") > 1 and not p.startswith("tools/attic/")]

    rows = []
    for rel in root:
        meta = scripts.get(rel) or {}
        rows.append(f"| `{Path(rel).name}` | {meta.get('class', '?')} | "
                    f"{'✅' if rel in scripts else '❌'} | {docstring_first_line(REPO / rel)} |")
    dirs = "\n".join(f"| `{d}` | {what} | {eg} |" for d, what, eg in DIRS)

    md = f"""# tools/ 目录说明（自动生成）

Status: Active
Domain: TOOLS
Canonical: `tools/README.md`
Related: `docs/arch/PYTHON_SCRIPT_MANAGEMENT.md`、`tools/script_registry.json`、`docs/WORKFLOWS.md`
Last updated: {datetime.date.today().isoformat()}
Owner: DSP_SIM

> 由 `tools/workflows/build_tools_index.py` 生成，**勿手改**。
> 规则：**根目录只放跨域 CLI**；按领域的能力放子目录；退役脚本进 `tools/attic/`
> （`production_allowed=false`，只读留档）。

## 1. 子目录职责

| 目录 | 放什么 | 例子 |
|---|---|---|
{dirs}

## 2. 根目录脚本（{len(root)} 个）

| 脚本 | 分类 | 已登记 | 说明（docstring 首行） |
|---|---|---|---|
{chr(10).join(rows)}

## 3. 统计

| 项 | 值 |
|---|---|
| 全仓脚本 | {len(all_py)} |
| 根目录 | {len(root)} |
| 子目录 | {len(sub)} |
| attic（退役） | {len(attic)} |
| 登记表 | `tools/script_registry.json` |

## 4. 新增脚本怎么放

1. 先判断能否扩展已有模块（`src/simads/**`）——能就不新建脚本；
2. 新建则选子目录（按领域）；根目录只接受**跨域 CLI**；
3. 在 `tools/script_registry.json` 登记（`class` 必填），否则 W14 脚本登记门 FAIL；
4. 要进工作流则在 `config/workflows.json` 加条目，W15 检查字段/入口/产物/门禁自洽；
5. 退役脚本 `git mv` 进 `tools/attic/`，登记表标 `maintenance` + `production_allowed=false`。
"""
    OUT.write_text(md, encoding="utf-8")
    print(json.dumps({"wrote": str(OUT), "root": len(root), "sub": len(sub),
                      "attic": len(attic), "total": len(all_py)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
