# 差分过孔通道（VIA）域入口

Status: Active
Domain: VIA
Canonical: `docs/via/README.md`
Related: `docs/README.md`, `docs/via/VIA_ARCHITECTURE.md`, `docs/via/VIA_TODO.md`
Last updated: 2026-11-29

## 先读什么

0. **方案（一个方案一个文件）**：
   - [`VIA_PARAM_MODEL_BOUNDARY_PROPOSAL.md`](VIA_PARAM_MODEL_BOUNDARY_PROPOSAL.md) — 参数化建模边界改造：参数化移出 HFSS，四阶段与验收判据；
   - [`VIA_BEND_CORNER_PROPOSAL.md`](VIA_BEND_CORNER_PROPOSAL.md) — 90° 弯折（R93）：两条已证伪的路 + 本方案几何/端口/验收判据；
   - [`VIA_PORT_SCHEME_PROPOSAL.md`](VIA_PORT_SCHEME_PROPOSAL.md) — 端口方案 A/B/C 对比与口径（diff-diff / diff-se / 4×SE）。
1. [`VIA_ARCHITECTURE.md`](VIA_ARCHITECTURE.md) — 这个域在做什么、哪些性质必须成立、契约落在哪。
2. [`VIA_TODO.md`](VIA_TODO.md) — 现在到哪一步、下一步是什么（唯一的状态事实源）。
3. [`VIA_GEOMETRY_ANALYSIS.md`](VIA_GEOMETRY_ANALYSIS.md) — 参数从哪来、A/B 挖空方案怎么选。
4. [`VIA_PORT_ANALYSIS.md`](VIA_PORT_ANALYSIS.md) — 端口怎么建、当前为什么不通过。
5. [`VIA_TASK_PROGRESS.md`](VIA_TASK_PROGRESS.md) — 历史证据（只追加，不覆盖失败）。

许可证问题（AEDT 起不来 / license 掉线）直接看
[`VIA_LICENSE_PLAYBOOK.md`](VIA_LICENSE_PLAYBOOK.md)。

## 再看什么（证据）

| 目标 | 位置 |
|---|---|
| 参数单一真源 | `projects/Diff_Via_Sim/model/diff_via_channel_spec.json` |
| 层叠定义 | `config/stackups/M9_6L_1P6MM.json` |
| 版图数据（可 diff） | `projects/Diff_Via_Sim/pcb/cmp_{A,B}/layout_*.json` |
| 几何自检结果 | `projects/Diff_Via_Sim/pcb/cmp_{A,B}/audit.json` |
| 逐层版图 | `projects/Diff_Via_Sim/pcb/cmp_{A,B}/model.svg` / `.png` |
| A/B 对比图 | `projects/Diff_Via_Sim/pcb/cmp_AB.png` |
| 端口与 S 参数 | `projects/Diff_Via_Sim/pcb/cmp_B/ports_edges.*` |
| 生成/检查脚本 | `tools/hfss/*.py` |

## 边界

- 本域只管"过孔通道"的几何与电磁结果，不承担仓库级的端口/求解框架设计。
- 改动几何口径（线宽、间隙、反焊盘、挖空、孔位）必须同步
  `DOCS_REGISTRY.md` 里的对应契约与 `VIA_TASK_PROGRESS.md` 的证据条目。
