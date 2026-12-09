# 契约登记表

Status: Active
Domain: DOCS
Canonical: `docs/DOCS_REGISTRY.md`
Related: `docs/README.md`, `docs/via/VIA_ARCHITECTURE.md`
Last updated: 2026-11-29

只登记**跨边界、稳定、可验证**的承诺。契约一经登记不物理删除，失效改 `superseded`。

| ID | 域 | 承诺（一句话） | 版本 | 正文位置 | 代码锚点 | 检查 | 登记日期 | 状态 |
|---|---|---|---|---|---|---|---|---|
| VIA-GEOM-01 | via | 线区横截面由 spec 反解，w/gap 沿线恒定，解析差分为 100 Ω | 1 | `docs/via/VIA_GEOMETRY_ANALYSIS.md` §2 | `src/simads/hfss/via_channel.py` | `audit_diff_via_pcb_layout.py` C 组 | 2026-11-29 | active |
| VIA-ANTI-02 | via | 内层反焊盘为「两圆 r=28.5 mil ∪ 57×29.8 mil 方框」的长圆槽，非矩形 | 1 | `docs/via/VIA_GEOMETRY_ANALYSIS.md` §3 | `tools/hfss/build_diff_via_pcb.py` | `audit_diff_via_pcb_layout.py` D 组（轮廓偏差 0.000 µm） | 2026-11-29 | active |
| VIA-RELIEF-03 | via | 信号层挖空按 `--relief` 口径，边界圆角，与焊盘净距 ≥ 共面间隙 | 1 | `docs/via/VIA_GEOMETRY_ANALYSIS.md` §4 | `tools/hfss/build_diff_via_pcb.py` | `audit_diff_via_pcb_layout.py` I 组 | 2026-11-29 | active |
| VIA-PORT-04 | via | 4 端口固定在 x=0/x=60 mm，参考为同层共面地 | 1 | `docs/via/VIA_PORT_ANALYSIS.md` §1 | `tools/hfss/create_gcpw_ports_edges.py` | `ports_edges.json`（4/4 挂参考） | 2026-11-29 | **pending**（S 参数未通过） |
| DCP-01 | diff_cpwg | 叠层 RO4003C 8 mil，只建模 L1/L2，L2 为完整地 | 1 | `docs/diff_cpwg/01_STACKUP_GEOMETRY_SIMSETUP.md` §1 | `tools/layout/generate_diff_cpwg_layout.py` 的 stackup_id | 2026-12-08 | active |
| DCP-02 | diff_cpwg | 差分 100 Ω / 单端 50 Ω，线宽由 `cpwg_synth` 反解、由 TDR 闭环 | 1 | `docs/diff_cpwg/00_DESIGN_PROPOSAL.md` §4 | `tools/score_diff_cpwg.py` G3 | 2026-12-08 | pending（待 M3） |
| DCP-03 | diff_cpwg | 分叉为 R4 圆弧 + 45° 直段，线宽在圆弧段锥到 w50 | 1 | `docs/diff_cpwg/01` §3.3 | layout JSON 的 trace 多边形 | 2026-12-08 | active |
| DCP-04 | diff_cpwg | 端口 2+2：P1_T1/P1_T2 差分对，P2/P3 为 launch 边缘端口 | 1 | `docs/diff_cpwg/02_CONTRACTS_AND_GATES.md` §2 | layout JSON `ports` | 2026-12-08 | active |
| DCP-05 | diff_cpwg | 连接器 TLF50-001：本体 Ø9.91、环 Ø4.34/Ø1.25、pitch 16 | 1 | `config/connectors/TLF50-001.json` | `docs/diff_cpwg/01` §3.5 | 2026-12-08 | active |
| DCP-06 | diff_cpwg | 40 GHz 口径：0.1–40 GHz、缝合孔 0.30 mm（λg/15） | 1 | `docs/diff_cpwg/01` §3.4、§5 | `tools/layout/generate_diff_cpwg_layout.py` via_pitch | 2026-12-08 | active || VIA-EVID-05 | via | 任何几何变更必须过 40 项审计并留 audit.json | 1 | `docs/via/VIA_ARCHITECTURE.md` 验证映射 | `tools/hfss/audit_diff_via_pcb_layout.py` | 退出码 0 且 error=0 | 2026-11-29 | active |

## 状态说明

- `active`：已生效，检查可复跑。
- `pending`：已实现但尚未满足验证门禁；**不得**当作既成事实引用。
- `superseded`：被新版本取代，保留历史行。

## 审核记录

| 契约 | 审核方 | 方式 | 结论 | 日期 |
|---|---|---|---|---|
| VIA-GEOM-01 | lead（自审 + 脚本复核） | 复算 audit.json | APPROVE_WITH_NOTES（阻抗待 TDR） | 2026-11-29 |
| VIA-ANTI-02 | lead | 复算轮廓采样 | APPROVE | 2026-11-29 |
| VIA-RELIEF-03 | lead | A/B 两版审计 | APPROVE_WITH_NOTES（口径未定稿） | 2026-11-29 |
| VIA-PORT-04 | lead | 读 s4p | REJECT（开路） | 2026-11-29 |
| DCP-01 | diff_cpwg | 叠层 RO4003C 8 mil，只建模 L1/L2，L2 为完整地 | 1 | `docs/diff_cpwg/01_STACKUP_GEOMETRY_SIMSETUP.md` §1 | `tools/layout/generate_diff_cpwg_layout.py` 的 stackup_id | 2026-12-08 | active |
| DCP-02 | diff_cpwg | 差分 100 Ω / 单端 50 Ω，线宽由 `cpwg_synth` 反解、由 TDR 闭环 | 1 | `docs/diff_cpwg/00_DESIGN_PROPOSAL.md` §4 | `tools/score_diff_cpwg.py` G3 | 2026-12-08 | pending（待 M3） |
| DCP-03 | diff_cpwg | 分叉为 R4 圆弧 + 45° 直段，线宽在圆弧段锥到 w50 | 1 | `docs/diff_cpwg/01` §3.3 | layout JSON 的 trace 多边形 | 2026-12-08 | active |
| DCP-04 | diff_cpwg | 端口 2+2：P1_T1/P1_T2 差分对，P2/P3 为 launch 边缘端口 | 1 | `docs/diff_cpwg/02_CONTRACTS_AND_GATES.md` §2 | layout JSON `ports` | 2026-12-08 | active |
| DCP-05 | diff_cpwg | 连接器 TLF50-001：本体 Ø9.91、环 Ø4.34/Ø1.25、pitch 16 | 1 | `config/connectors/TLF50-001.json` | `docs/diff_cpwg/01` §3.5 | 2026-12-08 | active |
| DCP-06 | diff_cpwg | 40 GHz 口径：0.1–40 GHz、缝合孔 0.30 mm（λg/15） | 1 | `docs/diff_cpwg/01` §3.4、§5 | `tools/layout/generate_diff_cpwg_layout.py` via_pitch | 2026-12-08 | active || VIA-EVID-05 | lead | 跑审计脚本 | APPROVE | 2026-11-29 |
