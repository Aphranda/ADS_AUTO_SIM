# Diff_Via_Sim（资产目录）

Status: Active
Domain: VIA
Canonical: `projects/Diff_Via_Sim/README.md`
Related: `docs/via/README.md`, `docs/via/VIA_GEOMETRY_ANALYSIS.md`, `docs/via/VIA_PORT_ANALYSIS.md`
Last updated: 2026-11-29

本目录是**运行产物与证据**，不是事实源。文档（架构、状态、口径）在 `docs/via/`：

- 先读：`docs/via/README.md`
- 状态：`docs/via/VIA_TODO.md`
- 证据日志：`docs/via/VIA_TASK_PROGRESS.md`

## 内容

```
model/                    3D Modeler 版（早期，几何对照）
  diff_via_channel_spec.json     参数单一真源
  diff_via_channel.aedt          工程
  diff_via_channel_build.json    建模报告（实体回读 + Validation）
  diff_via_channel_audit.json    30 项解析审计
pcb/                      HFSS 3D Layout 版（主线）
  cmp_A/                  方案 A：L1/L6 挖空 = 内层 28.5 mil
  cmp_B/                  方案 B：L1/L6 挖空 = 焊盘 + 共面间隙（含 4 端口）
  cmp_AB.png              两方案局部对比图
literature/               参考论文摘要
```

每个 `cmp_*` 目录下的文件：`diff_via_pcb_*.aedt`（工程）、`layout_*.json`（可 diff 的版图）、
`build.json`、`audit.json`、`model.svg` / `model.png`；`cmp_B` 另有 `ports_edges.json` 与 `ports_edges.s4p`。

## 重新生成

```powershell
python tools/hfss/build_diff_via_pcb.py `
  --spec projects/Diff_Via_Sim/model/diff_via_channel_spec.json `
  --stackup config/stackups/M9_6L_1P6MM.json `
  --project projects/Diff_Via_Sim/pcb/cmp_B/diff_via_pcb_b.aedt `
  --layout-out projects/Diff_Via_Sim/pcb/cmp_B/layout_b.json `
  --out projects/Diff_Via_Sim/pcb/cmp_B/build.json --skip-ports --relief cpw

python tools/hfss/audit_diff_via_pcb_layout.py --spec ... --stackup ... --layout ...
python tools/hfss/render_diff_via_layout_svg.py --layout ... --stackup ... --out ....svg
```

工程 `.aedb/`、`.aedtresults/`、`*.s4p`、原始 `.pptx` 不进版本库（见 `.gitignore`）。
