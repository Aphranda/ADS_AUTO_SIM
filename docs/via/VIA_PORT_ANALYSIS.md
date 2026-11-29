# VIA 端口分析与审查

Status: Active
Domain: VIA
Canonical: `docs/via/VIA_PORT_ANALYSIS.md`
Related: `docs/via/VIA_ARCHITECTURE.md`, `docs/via/VIA_GEOMETRY_ANALYSIS.md`
Last updated: 2026-11-29

## 1. 端口设计

4 个 GCPW 端口，参考导体取**同层共面地**（不是内层地）：

| 端口 | 层 | 位置 | 信号图元 | 参考图元 |
|---|---|---|---|---|
| P1a | ETCH_TOP | x = 0 | `trace_top_a` | `cpw_gnd_etch_top_dn` |
| P1b | ETCH_TOP | x = 0 | `trace_top_b` | `cpw_gnd_etch_top_up` |
| P2a | ETCH_BOTTOM | x = 60 mm | `trace_bottom_a` | `cpw_gnd_etch_bottom_dn` |
| P2b | ETCH_BOTTOM | x = 60 mm | `trace_bottom_b` | `cpw_gnd_etch_bottom_up` |

边号是确定的：走线多边形的点序为「起点左 → 拐点左 → 过孔左 → 过孔右 → 拐点右 → 起点右」，
所以 **edge 5 = 起点端面（x=0）**、**edge 2 = 终点端面（x=60 mm）**；
共面地带的内边缘是 L1 的 edge 0、L6 的 edge 2。

## 2. 建端口的三条路径（结论：只保留一条）

| 路径 | 结果 | 结论 |
|---|---|---|
| EDB 离线改 `.aedb`（AEDT 关闭） | 存盘成功，重开工程 `port_list` 为空 | 不可用：`.aedt` 会重新生成 `.aedb` |
| AEDT 活会话里改 `app.modeler.edb` | 同上，且 `save_project` 后仍为空 | 不可用 |
| AEDT 布局编辑器 `CreateEdgePort` + `AddRefPort` | 4 端口持久化，可求解 | **采用**（`tools/hfss/create_gcpw_ports_edges.py`） |

早期两条路径的脚本归档在 `archive/diff_via_sim_2026-11/tools/`。

另：`ValidateFullDesign` 即使端口开路也会返回 True，**不能**用来判定端口正确性。

## 3. 求解结果（cmp_B，Setup_0to38G）

设置：max passes 2、ΔS 0.08、401 点插值扫频，耗时 1017.9 s。

| f (GHz) | S11 | S21 | S31 | S41 |
|---|---|---|---|---|
| 1.04 | −8.4 | −18.4 | −1.1 | −26.6 |
| 5.04 | −0.3 | −52.4 | −70.6 | −60.9 |
| 9.97 | −1.6 | −16.2 | −23.2 | −22.8 |
| 19.00 | −0.1 | −71.3 | −118.7 | −96.9 |
| 38.00 | −0.0 | −64.2 | −100.3 | −105.6 |

## 4. 审查结论：**不通过**

判据：`S11 ≈ 0 dB` 且 `S31 < −70 dB` 等价于端口开路，
一条 60 mm 连续走线不可能出现；1 GHz 时 S31 = −1.1 dB 尚可，高频完全不通。

两种可能，必须按顺序排除：

1. **网格未收敛**（优先怀疑）：只跑 2 次自适应、ΔS 0.08，插值扫频数据不可信。
2. **端口类型**：当前是 repo 模板的 **Gap** 端口（原用于同层共面滤波器，跨 0.2 mm 共面缝）；
   GCPW launch 更常用 **Wave** 端口（vertical extent 覆盖到 INNER1）。

## 5. 下一步

- T07：`MaxPasses = 6`、`MaxDeltaS = 0.02`、101 点重跑；门禁 `S11 < −10 dB`、`S21 > −4 dB @19 GHz`。
- 若仍开路，T08：`hfss_type` 改 `Wave`，`vertical_extent_factor` 提到覆盖 INNER1，再跑同一门禁。
- 只有门禁通过后，才允许把 `Sdd11/Sdd21/Scc11/Scd21` 四张曲线作为交付。

## 6. 证据

| 内容 | 路径 |
|---|---|
| 端口创建记录 | `projects/Diff_Via_Sim/pcb/cmp_B/ports_edges.json` |
| S 参数 | `projects/Diff_Via_Sim/pcb/cmp_B/ports_edges.s4p` |
| 工程 | `projects/Diff_Via_Sim/pcb/cmp_B/diff_via_pcb_b.aedt` |
| 建端口脚本 | `tools/hfss/create_gcpw_ports_edges.py` |
| 后处理脚本 | `tools/hfss/plot_diff_via_pcb_sparams.py` |
