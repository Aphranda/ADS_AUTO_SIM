# VIA 架构

Status: Active
Domain: VIA
Canonical: `docs/via/VIA_ARCHITECTURE.md`
Related: `docs/via/VIA_TODO.md`, `docs/via/VIA_TASK_PROGRESS.md`, `docs/DOCS_REGISTRY.md`
Last updated: 2026-11-29

## 文档接口

- 状态与主线：`VIA_TODO.md`（唯一 TODO 事实源）。
- 证据与失败：`VIA_TASK_PROGRESS.md`（只追加）。
- 参数口径：`VIA_GEOMETRY_ANALYSIS.md`；端口结论：`VIA_PORT_ANALYSIS.md`。
- 本文件只写**稳定语义与不变量**，不写进度、不写单次测量值。

## 范围与边界

范围内：60 mm 差分链路（L1 走线 → 差分过孔 → L6 走线）在 M9 六层 1.6 mm 板上的
参数化建模、几何自检、端口与 S 参数流程。

范围外：叠层选型论证、板材认证、整板布线规则、量产 DFM 签核。

技术路线：**HFSS 3D Layout（层叠驱动、EDB）**，不是 3D Modeler；
3D Modeler 版只作为几何对照保留在 `projects/Diff_Via_Sim/model/`。

## Owner 与不变量

Owner：lead（本域唯一写者）。

不变量（任何修改都不得破坏，均由 `tools/hfss/audit_diff_via_pcb_layout.py` 机检）：

1. **层叠唯一**：铜厚 35 µm、介质按 `config/stackups/M9_6L_1P6MM.json`，总厚 1.6 mm，六铜五介质。
2. **线区 100 Ω 差分截面**：线宽与间隙由 spec 反解，线区各处的 w/gap 恒定。
3. **过孔参数取自讲义**：钻孔 Ø0.254 mm、焊盘 Ø0.457 mm、反焊盘半径 28.5 mil，
   反焊盘为"两圆 r=28.5 mil（中心 y=±14.9 mil）∪ 57×29.8 mil 方框"的长圆槽，**不是矩形**。
4. **信号层挖空**：由 `--relief` 决定口径——`cpw`（焊盘+共面间隙）或 `uniform`（同内层 28.5 mil），
   挖空边界必须圆角，且与焊盘边缘净距 ≥ 共面间隙。
5. **斜角收拢**：线从线区 pitch（0.427 mm）在 0.7 mm 内斜拉到过孔 pitch（0.757 mm），不得用直角台阶。
6. **地孔规范**：4 个回流孔贴反焊盘四角；共面地缝合孔间距 ≤ 2.5 mm，且不得与信号孔焊盘相碰。
7. **端口位置**：4 个端口固定在 x=0（L1）与 x=60 mm（L6），参考导体必须是同层共面地。

## 数据/状态模型

```
spec (JSON)  ──build──▶  layout (JSON: 每层图元)  ──AEDT──▶  .aedt
   │                          │
   └── 层叠 (stackup JSON)     └──audit──▶ audit.json（40 项）
                                └──render──▶ model.svg / .png
```

- `spec` 是唯一参数真源；`layout` 是可 diff 的中间表示；几何一律由脚本生成，不在 GUI 手改。
- 版本用目录区分（`cmp_A` / `cmp_B`），新方案新目录，不覆盖旧工程。

## 跨域契约

登记在 `docs/DOCS_REGISTRY.md`：`VIA-GEOM-01`、`VIA-ANTI-02`、`VIA-RELIEF-03`、
`VIA-PORT-04`、`VIA-EVID-05`。本文件只引用 ID，不复述正文。

## 失败与恢复

| 失败形态 | 已知根因 | 恢复动作 |
|---|---|---|
| AEDT 起不来 / 卡 10 分钟以上 | 1055 端口被 NI 服务占用，或 license 未起 | 走 `VIA_LICENSE_PLAYBOOK.md` |
| `ValidateFullDesign` 通过但端口开路 | 该 API 不校验端口几何；EDB 侧端口会被 `.aedt` 缓存覆盖 | 只信 S 参数；端口用 `create_gcpw_ports_edges.py` 在 AEDT 侧建 |
| 平面多边形自交、铜皮压走线 | 反焊盘用矩形或圆弧扫掠方向错 | 用长圆槽 + 逐站 `check_gcpw_layers.py` 复核 |
| 求解结果"低频通高频断" | 自适应次数不足（ΔS 未收敛） | 重跑 6 次自适应 / ΔS 0.02，再判端口 |

## 验证映射

| 不变量 | 验证手段 | 证据 |
|---|---|---|
| 1–6 | `audit_diff_via_pcb_layout.py`（40 项） | `pcb/cmp_*/audit.json` |
| 2（阻抗） | 解析 + 待 TDR | `pcb/cmp_B/ports_edges.s4p`（未通过） |
| 5、6 | `check_gcpw_layers.py` 逐站复核 | 控制台输出 |
| 7 | `create_gcpw_ports_edges.py` + 参考挂接结果 | `pcb/cmp_B/ports_edges.json` |
| 文档 | `tools/docs/check_docs_gate.py` | 门禁输出 |
