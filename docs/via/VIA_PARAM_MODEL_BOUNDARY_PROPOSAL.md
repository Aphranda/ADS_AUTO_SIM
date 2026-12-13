# 差分过孔通道：参数化建模边界改造方案（VIA_PARAM_MODEL_BOUNDARY_PROPOSAL）

Status: Draft v0.1
Domain: VIA
Canonical: `docs/via/VIA_PARAM_MODEL_BOUNDARY_PROPOSAL.md`
Related: `docs/arch/ARCH_LAYOUT_CODE_CONSTRAINT.md`（LAYOUT-CODE-01 约束）、`docs/arch/HFSS_LAYOUT_JSON_INTERFACE.md`（版图/端口文件契约）、`docs/via/VIA_ARCHITECTURE.md`、`docs/via/VIA_TODO.md`、`docs/via/VIA_BEND_CORNER_PROPOSAL.md`、`docs/via/VIA_PORT_SCHEME_PROPOSAL.md`、`docs/dsp_sim/PARAM_MODELING.md`、`docs/dsp_sim/LOG_CONVENTIONS.md`
Last updated: 2026-12-13
Owner: HFSS Automation

> 本文是 `ARCH_LAYOUT_CODE_CONSTRAINT.md`（LAYOUT-CODE-01）的**实施方案**：
> 把"在 HFSS 里建模"改成"代码生成版图 → 导入 HFSS → 只在 HFSS 里建端口 + 求解导出"。
> 目标读者：改这条链路的人。每一个阶段都有可跑的验收判据，不靠口头完成。

## 0. 边界改造定义（本文的核心）

"参数化建模边界"= **代码侧与 HFSS 侧各自负责什么**。本方案要改的就是这条线：

| 内容 | 现状（HFSS 内建模） | 改造后（HFSS 外建模） |
|---|---|---|
| 参数（37 个：线宽/间距/长度/钻孔/焊盘/反焊盘/对间距/地孔节距/残桩/背钻/连接器段） | 写成 **HFSS design variables**，改一个值就在 .aedt 里重建 | 留在 **spec JSON + 版图文件的 `metadata.params`**；改参数 = 重新生成版图文件 |
| 几何（走线/过孔/焊盘/平面/叠层） | pyaedt `modeler.create_*` 在 HFSS 里造 | **纯代码**生成 layout JSON / EDB，**导入** HFSS；HFSS 里不再造几何 |
| 端口（wave/edge/lumped/differential/circuit） | HFSS 里建（本来就合规） | **不变**：仍在 HFSS 里建（属仿真设置，不是版图操作） |
| 仿真设置（setup/sweep/边界/网格） | HFSS 里设 | **不变**：仍在 HFSS 里设 |
| 交付物 | `.aedt`（二进制） | 版图文件（文本/EDB）+ s4p + manifest；`.aedt` 不入库 |

一句话：**把"参数化"从 HFSS 工程里搬出来，放到 spec + 生成器；HFSS 只做"导入 + 端口 + 求解"。**
边界挪动之后，参数化能力不丢，丢的是"在 HFSS 里改变量"这个动作。

## 1. 结论与范围

| 项 | 决定 |
|---|---|
| 建模位置 | **HFSS 之外**：由生成器把 spec 展开成版图文件（layout JSON / EDB） |
| HFSS 里的工作 | 导入版图、**生成端口**（任意端口类型）、加仿真边界、求解、导出 s4p |
| 版图载体 | PCB 类结构（本项目的差分过孔通道）优先 **EDB（pyedb）**；简单 2.5D 板用 **layout JSON**（既有契约） |
| 参数化载体 | **spec JSON**（生成器输入）+ 版图文件里的 `metadata.params`；HFSS 工程不再承担参数化 |
| 不在范围 | 端口类型选择与端口几何（属仿真设置）、叠层材料库、S 参数打分口径 |

## 2. 为什么（评估摘要）

依据 `ARCH_LAYOUT_CODE_CONSTRAINT.md` 与 `HFSS_LAYOUT_JSON_INTERFACE.md`，两条路线在本项目里的实测差异：

| 维度 | HFSS 外建模（本方案） | HFSS 内建模（现状） |
|---|---|---|
| 可 diff / 可审计 | 版图是文本/结构化数据，可入库可对比 | `.aedt` 是二进制；本轮刚把 34 个 `.aedt` 取消 Git 跟踪 |
| 几何正确性 | 叠层/过孔/反焊盘/平面由版图引擎原生处理 | 手写 box/cylinder 拼装，**曾出现 10 条 `Parts … intersect`**，靠补布尔合并才解得出 |
| 参数化 | spec + 生成器；变体 = 一个版图文件 | 37 个 design variables 在 `.aedt` 里 |
| 端口 | 版图文件声明 + HFSS 内创建（合规） | HFSS 内创建（合规） |
| 复用 | 同一版图可供 HFSS/ADS 使用 | 只能 HFSS 用 |

**代价**：HFSS 工程里不再有 design variables（等价物是 spec + `metadata.params`），
需要你用"重新生成 + 重新导入"代替"改变量重解"。这是本方案唯一需要明确接受的口径变化。

## 3. 目标架构

```text
config/stackups/<id>.json          叠层（已有，M9_6L_1P6MM 等）
        │
spec JSON （projects/Diff_Via_Sim/model/diff_via_channel_spec.json）
        │  tools/layout/generate_diff_via_channel_layout.py   ← 新增（纯计算，无 AEDT）
        ▼
layout JSON（shapes: polygon/via/boundary + ports[] + metadata.params）
        │  或 pyedb 直接生成 .aedb（PCB 类结构的原生载体）
        ▼
HFSS 3D Layout 导入（tools/hfss/run_*_3dlayout.py）
        │  ← 只做：导入 + 端口 + 边界 + setup/sweep
        ▼
求解 → 导出 s4p → 打分（tools/score_channel_mixed_mode.py）→ manifest/receipt
```

## 4. 数据契约与字段映射

### 4.1 版图文件契约（沿用既有，不新造）

| 段 | 字段 | 来源 |
|---|---|---|
| `units` / `layout_id` | mm、`Diff_Via_Sim_<variant>` | spec |
| `shapes[]` | `kind ∈ {polygon, via, boundary}`、`layer`、`net`、坐标 | 生成器 |
| `ports[]` | `name`、`number`、`x`、`y`、`width`、`layer`、`orientation_deg`、`metadata.hfss.{port_type, differential_pairs}` | 生成器 + spec.ports |
| `metadata.params` | 37 个参数的**原始值**（含单位） | spec |
| `metadata.geometry_validation` | 面积/数量自检结果 | 生成器 |

端口类型沿用 `HFSS_LAYOUT_JSON_INTERFACE.md`：`edge-gap` / `wave` / `pin-gap`，
差分对用 `metadata.hfss.differential_pairs` 声明（`positive`/`negative`/参考阻抗 100/25 Ω）。

### 4.2 37 个参数 → 版图元素

| spec 参数（HFSS 变量名） | 值/来源 | 版图里的落点 |
|---|---|---|
| `Trace_w` / `Trace_gap` / `Pitch` | 阻抗反解 + 对间距 | L1/L6 走线 polygon 的宽度与中心距 |
| `L_top` / `L_total` | 段长 | L1 走线终点 / L6 走线终点 |
| `Via_x` / `Via_r` / `Pad_r` / `Anti_r` | 过孔位置/钻孔/焊盘/反焊盘 | `shapes[kind=via]` + 平面上的反焊盘挖空 |
| `Gnd_r` / `Gnd_pad` / `Gnd_dx` / `Gnd_dy` | 地孔 | 4 个地孔 via + 平面连接 |
| `Cu_t` / `Die_h` / `Board_t` / `z0..z11` | 叠层厚度链 | 由 `config/stackups/<id>.json` 提供，**不再手算 z 变量** |
| `Pad_l` / `Pad_w`（连接器段） | S2 | L1 端部矩形 polygon |
| `Bend_dy` | 弯折（未实现） | R93 落地后作为 path 元素 |
| `Air_m` / `Air_h` / `Port_h` / `Port_w` / `Se_m` | 仿真域与端口尺寸 | **不是版图**：Air 进 HFSS 边界；Port_* 进 HFSS 端口参数 |

> 关键变化：`z0..z11` 这 12 个坐标变量由叠层配置取代，HFSS 里不再需要它们。

## 5. 组件与接口

| 组件 | 状态 | 输入 | 输出 | 说明 |
|---|---|---|---|---|
| `tools/layout/generate_diff_via_channel_layout.py` | **新增** | spec JSON + stackup JSON | layout JSON | 纯计算；复用 `simads.hfss.via_channel` 的**参数与几何数学**，只把"写 AEDT 实体"换成"写 shapes" |
| `tools/layout/generate_*_layout.py` | 已有 | 项目配置 | layout JSON | 可复用其 shapes 约定 |
| `tools/hfss/run_hfss3dlayout_filter_verdict.py` | 已有 | layout JSON + 项目配置 | HFSS 3D Layout 工程 + s4p | 导入/端口/setup/sweep 的现成入口 |
| `tools/workflows/run_param_channel.py`（W12） | **改造** | spec + variants | runs/<run_id>/ + s4p + score | 把"build AEDT"换成"generate layout + import" |
| `tools/hfss/build_diff_via_channel.py` | 降级 | spec | `.aedt` | 过渡期对照用，标 `maintenance`，`creates_layout_geometry` 例外随迁移关闭 |
| `tools/contracts/check_layout_contract.py` | 已有 | layout JSON | 契约检查 | 入库前门禁 |
| `tools/score_channel_mixed_mode.py` | 已有 | s4p | score | 不变 |

## 6. 分阶段实施与验收

### 阶段 A：生成器（不改 HFSS 侧）

- 新增 `generate_diff_via_channel_layout.py`，对既有 5 个变体（base/anti32/pitch35/stub064/backdrilled）各生成一份 layout JSON。
- **验收**：
  1. `check_layout_contract.py` 对每份 JSON PASS；
  2. 生成器自检：走线面积、过孔数（2 信号 + 4 地）、平面数（4）、端口数（2）与 spec 一致；
  3. JSON 与现有 `build.json` 的几何 bbox 对得上（容差 ≤1 µm），写成 `parity_<variant>.json`。

**阶段 A 进展（2026-12-13）**：

| 项 | 状态 | 证据 |
|---|---|---|
| 生成器 `tools/layout/generate_diff_via_channel_layout.py` | ✅ 已实现（纯计算，不启 AEDT） | 285 脚本登记表 |
| 叠层配置 `config/stackups/DIFF_VIA_6L_1P6358.json` | ✅ 由 spec 推导（6 铜 + 5 介质，Cu 1.4 mil / D 11.2 mil / Dk 3.5） | 与 spec 的 board 1.6358 mm 一致 |
| layout JSON（quick / baseline50） | ✅ 已生成 | `projects/Diff_Via_Sim/layout/{quick,baseline50}/layout.json` |
| 契约检查 | ✅ **28 项 0 失败**（4 个 terminal 端口 `P1_T1/P1_T2/P2_T1/P2_T2` + `layer_map_version=profile-default-v1`） | 直接用 `simads.geometry.validate_layout_contract` 校验 |
| 解析成几何对象 | ✅ `layout_io.load_layout` → 41 shapes / 6 layers，`collect_layout_summary` 正常 | 无需 AEDT |
| bbox 与 spec 一致 | ✅ quick 0–20 mm、baseline50 0–50 mm | `geometry_validation.bbox_mm` |

**阶段 A 发现（影响阶段 B）**：现有 3D Layout 导入入口（`simads.hfss.build`）按
`stackup.geometry.signal_layer / reference_ground_layer / via_top / via_bottom` 建**单信号层**几何，
而本通道是 L1↔L6 双信号层 + 过孔贯穿，导入路径需要扩展（或按 §9 待确认第 2 项改用 EDB/pyedb 路径）。

### 阶段 B：导入链路（单变体打通）

- 用 `run_hfss3dlayout_filter_verdict.py`（或抽 `run_param_channel_3dlayout.py`）导入 base 变体，端口在 HFSS 里建，求解导出。
- **验收**：
  1. `ValidateCircuit`/`validate_full_design` 通过，无 `Parts … intersect`；
  2. s4p 端口数与端口类型符合 spec；
  3. 与现有 modeler 模型同 spec 对比：`|ΔSDD21| ≤ 1 dB`、`|ΔZdiff| ≤ 3 Ω`、`|ΔSCD21| ≤ 6 dB`；
  4. 求解时间与现有路径同量级（base 20 mm/0–10 GHz ≤ 300 s）。

**阶段 B 进展（2026-12-13）——多信号层导入已打通（build-only）**：

| 项 | 结果 | 证据 |
|---|---|---|
| 扩展点 | `simads.hfss.layout._shape_layer`：认可 shape 的 `metadata.copper_layer`，逐实体落到 L1..L6；via 支持逐实体 `via_top_layer/via_bottom_layer` | `src/simads/hfss/layout.py` |
| 平面反焊盘 | 生成器把反焊盘窗切成平面矩形（`plane_L2_w/_e/_s/_n` 等），避免信号过孔与内层平面短路 | `layout/quick/layout.json`（35 shapes / 25 rects） |
| 端口 | 4 个 edge-gap 端口（`P1_T1/P2_T1/P1_T2/P2_T2`），`metadata.hfss` 指明 primitive/edge/信号层/参考层；差分对在 `metadata.hfss.differential_pairs` | 同上 |
| 导入 | `run_hfss3dlayout_filter_verdict.py --build-only --port-type layout` **exit 0**，`geometry_count=41`，`validation.passed=true`，`aedt_status=1`（ValidateCircuit 通过），工程已保存 | `layout/quick/import_ports2.log` |
| 遗留告警 | `diel_2..diel_5 ambiguous net assignment`（可能 SIG/GND 短接）——不影响 ValidateCircuit，但求解前必须查清 | 同上 |

**阶段 B 求解尝试（2026-12-13）：导入能解，但端口与走线未绑到同一网络**

| 尝试 | 配置 | 结果 |
|---|---|---|
| 1 | edge-gap 端口 | 求解 92 s，导出 4 端口数据（文件名仍叫 `.s2p`，**工具命名 bug**），`S11 ≈ 0 dB`、`S21 -41 dB @0.05 GHz` |
| 2 | wave 端口 | 与 1 逐字节相同 → 端口类型不是原因 |
| 3 | `--reference-ground-ports` | 仍相同 |
| 4 | 两条走线拆成 `SIG_A` / `SIG_B` 两网 | EDB 里出现 `SIG_A/SIG_B`，但**端口网络是 `P1_T1/P1_T2/P2_T1/P2_T2`**，端口与走线不在同一 net → 端口悬空（`S11≈0 dB` 的来源） |

**结论（下一轮入口）**：需要在建端口时把**走线图元绑到端口网络**（或先按端口名建 net、再把图元挂上去），
并用 4 端口 `.s4p` 命名导出（现在是 `.s2p`，导致 `skrf` 与自带 `*_trace.csv` 都按 2 端口解析，读数不可用）。

**阶段 B 进展（2026-12-13，第二轮）：端口已绑到走线网络**

| 项 | 结果 | 证据 |
|---|---|---|
| 绑定工具 | 新增 `tools/hfss/bind_layout_ports_edb.py`：打开已保存的 `.aedb`，用 `excitation_manager.create_edge_port_on_polygon(signal, reference)` 建端口（走线 + 参考平面双绑定） | 工具已登记（286 脚本） |
| 绑定结果 | 4 个端口全部 `created=true`，端口网络变成 **SIG_A / SIG_B**（不再是 `P1_T1…` 独立网络） | `layout/quick/port_bind.json` |
| 几何 | `--skip-ports` 建几何：41 个图元、工程已保存 | `build_noports2.log` |
| 求解 | `Setup_4to10G` 求解返回 "solved correctly"（8 s），但导出 `ExportNetworkData` 失败 | `solve_bound.log` |

**下一轮**：修导出（或改用 `--export-only` 重试）+ 检查 8 s 求解是否有效；随后用 4 端口数据算 SDD/SCD 并做对照。

**阶段 B 进展（2026-12-13，第三轮）：定位到"求解无效"的真正原因**

| 诊断 | 结果 | 证据 |
|---|---|---|
| 打开 `dv_3dl_bound.aedt` | `ports: []` → AEDT 认为**没有激励**，求解 8 s 即报 `No excitations are defined` | `.simads/diag_solve.py` 输出 |
| 检查 EDB | 用 `excitation_manager.create_edge_port_on_polygon` 建的端口**保存后消失**（`edb.ports` 为空） | 重新只读打开 `dv_3dl_bound.aedb` |
| 端口网络重绑 | `EdgeTerminal.net` 无 setter，无法把端口改挂到 `SIG_A/SIG_B` | `.simads/assign_port_net.py` |
| 边编号 | 仓库约定 `RECT_EDGE_BY_SIDE = {top:0,left:1,bottom:2,right:3}`，我们用的 1/3（left/right）是**对的**，不是编号问题 | `src/simads/hfss/ports.py` |

**结论**：app 级端口能被 AEDT 识别（第一轮那 4 个端口），但模型电气上仍是开路；pyedb 建的"双绑定"端口不持久。
下一步（阻塞项）：

1. 用**已知良好的简化结构**（例：同一 layout 契约下的 2 层 50 Ω 微带）跑通"导入→端口→求解→S 参数合理"，隔离问题在"导入链路"还是"我们的 6 层通道布局"；
2. 若链路没问题，再查通道的过孔/焊盘连接（L1 焊盘 vs 过孔柱 vs L6 焊盘）。

**阶段 B 进展（2026-12-13，第四轮）：隔离实验证明导入链路本身是好的**

隔离件：`projects/Diff_Via_Sim/layout/iso2l_entry/layout.json` —— RO4003C 8 mil 双层、20 mm 单端 50 Ω 微带、2 个 edge-gap 端口（`input_feed`/`output_feed` 形状名 + `--p1-edge 1 --p2-edge 3`）。

| 指标 | 值 | 判读 |
|---|---|---|
| S11 @0.05 GHz | **−60.8 dB** | 端口与参考连接正常 |
| S11 @10 GHz | **−32.0 dB** | 回损良好 |
| S21 @0.05 GHz | −0.007 dB | 传输正常 |
| S21 @10 GHz | −0.78 dB | 20 mm 微带损耗合理 |
| 求解 | `Setup_4to10G solved correctly`，1 m 23 s | 正常量级 |

**结论**：`layout JSON → HFSS 3D Layout → edge-gap 端口 → 求解 → s2p` 这条**导入链路是通的**；
6 层通道模型的开路问题出在**通道自身**（端口建法/参考层方向/过孔-焊盘连接），不是导入能力。

**下一轮**：把通道布局改成与隔离件同一套"可用配方"——端口形状命名 + 显式 edge + 方向（L6 底面微带的参考平面在上方，
`Layer Alignment` 可能需要 `Lower`），再逐端验证（先只建近端 2 端口，确认 S11 正常后再加远端）。

### 阶段 A/B 补强：**逐层参数化**（2026-12-13，第五轮）

需求（用户）：**SP8T 是 4 层，每一层都需要改动参数化**——不只是信号层，内层平面/反焊盘也要能按层改。

实现：

| 项 | 内容 | 证据 |
|---|---|---|
| spec 字段 | `via.anti_pad_radius_mil`（全局默认）+ **`via.anti_pad_radius_mil_by_layer`**（按层覆盖，键为 `L2..L5`） | `projects/Diff_Via_Sim/layout/layer_var/spec.json` |
| 生成器 | 每个内层单独计算反焊盘窗口并切分平面（`split_planes_around_clearances(..., layer=)`） | `tools/layout/generate_diff_via_channel_layout.py` |
| 逐层生效验证 | 只在 L4 覆盖为 40 mil：**仅 L4** 的平面片段高度由 1.8976 → 1.6055 mm，L2/L3/L5 不变 | `layout/layer_var/layout.json` vs `layout/quick/layout.json` |
| 扫描入口 | W12 的 override 支持点路径：`via.anti_pad_radius_mil_by_layer.L4=40`（实测可解析） | `run_param_channel.apply_overrides` |

**三层隔离结果（本轮）**：同一套端口配方（`input_feed`/`output_feed` + 显式 edge + `em-boundary`）在
**6 层叠层的 L1 微带**上通过：`S11 -49.3 dB @0.05 GHz`、`S21 -0.006 dB → -0.13 dB @4 GHz`（`layout/iso6l_l1/run/*_trace.csv`）。

### 方案取舍评估（2026-12-13）：新生成器 vs 既有 `build_diff_via_pcb.py`

| 维度 | A. 新生成器 `generate_diff_via_channel_layout.py` | B. 既有 `build_diff_via_pcb.py` | 结论 |
|---|---|---|---|
| 叠层来源 | **由 spec 推导**（`DIFF_VIA_6L_1P6358`：Cu 1.4 mil / Die 11.2 mil），与 60 mm 通道 spec、W12 扫描一致 | `M9_6L_1P6MM`（内层铜 0.0175 mm，与 spec 的 0.0356 mm **不一致**） | A 赢 |
| 参数化覆盖 | 37 个 spec 参数 + **逐层反焊盘覆盖**（`anti_pad_radius_mil_by_layer`） | w/gap/length/via/relief（走线为主，未见逐层覆盖） | A 赢 |
| 端口建法 | 端口声明齐全（signal/reference/edge），但 app 级建端口电气 OPEN；EDB 建端口不持久 | **EDB 端口用 terminal_point/reference_point 双点绑定**（P1a/P1b/P2a/P2b 均 `ok:true`），保存时报 `Failed to save database` | B 的建法更对，A 的声明更全 → **合并** |
| 契约/门禁 | layout JSON 通过 `validate_layout_contract` **28/28** | 无契约检查记录 | A 赢 |
| 现状证据 | 6 层导入 41 图元 + ValidateCircuit 通过；隔离件 S11 −49 dB 证明链路可用 | `build.json status=ok`、`audit.json pass`，但 ports.json `failed` | 平（都需要修端口） |

**评估结论**：**不是二选一，而是合并**——
以 **A（spec 驱动生成器）** 作为唯一版图来源（叠层、逐层参数、契约都在它这里），
把 **B 的端口创建方式**（在 build 会话内、保存之前，用 EDB `terminal_point`/`reference_point` 双点绑定）
移植进 `create_layout_ports` 的 `layout` 分支；B 本身退为参考实现（不再维护两套）。

**理由**：B 的端口点位法已被证明"能建出来且 `ok:true`"，失败点在保存时机（AEDT 持有工程）；
A 的叠层/参数/契约是当前所有结论的分母，换成 M9 会让 60 mm 基线与 W12 角点表全部失去可比性。

### 阶段 B 阻塞记录（2026-12-13，第七轮）：AEDT 崩溃

按合并方案实现"双导体波端口"（`app.create_wave_port_from_two_conductors([signal, ref_pad], [edge, ref_edge])`）后，
实跑在本机 **AEDT 2026 R1 直接崩溃**（Electronics Desktop has encountered a problem），日志里的直接错误是：

```text
PyAEDT ERROR: ... layer_stackup.py, line 1703, in layers
PyAEDT ERROR: infos = [i.split(": ") for i in infos]
PyAEDT ERROR: 'nonetype' object is not iterable on create_via
```

即 `create_via` 触发 pyaedt 的叠层查询时拿到 `None`，随后迭代 `None` 抛异常并拖崩 AEDT。
同一批代码在 2 层夹具与 6 层 L1 微带（无 via）上通过，说明**触发点是"多过孔 + 自建叠层"组合**。

**当前状态**：双导体端口分支已实现（`src/simads/hfss/ports.py`）、生成器已输出 `ref_pad_*`，
但 6 层通道的求解验证被 AEDT 崩溃阻断。下一步候选：

1. 绕开 pyaedt `create_via`：改用 EDB 的 via API（`edb.modeler.create_via` / padstack）建过孔；
2. 或把 6 层通道拆成"无过孔直连（L1 全通）+ 过孔单独验证"两步，先证明多信号层求解，再补过孔；
3. 每次崩溃后清理 `.simads/aedt_automation.lock`（残留锁会让下一次运行直接卡死 10 分钟）。

### 阶段 B 隔离矩阵（2026-12-13，第八轮，最新）

| 用例 | 叠层 | 过孔 | 端口 | 结果 | 判读 |
|---|---|---|---|---|---|
| 2 层 20 mm 微带 | RO4003C 8 mil | 无 | edge-gap ×2 | **S11 −60.8 dB / S21 −0.78 dB @10 GHz** | 链路可用 |
| 6 层 L1 微带 | DIFF_VIA_6L | 无 | edge-gap ×2 | **S11 −49.3 dB / S21 −0.13 dB @4 GHz** | 顶面（参考在下）OK |
| 6 层 L6 微带 | DIFF_VIA_6L | 无 | edge-gap ×2 | S11 −30 dB @0.05 GHz 但 **−4.2 dB @2.5 GHz、−5.1 dB @10 GHz**；S21 −0.009 → −2.2 dB | 底面（参考在上）**端口方向不对**，高频回损差 |
| 6 层差分通道 | DIFF_VIA_6L | 有 | 4 × wave（双导体） | **AEDT 崩溃**（`create_via` → pyaedt 叠层查询 `None`） | 过孔+自建叠层组合触发 |

**剩余两个明确问题**：

1. **底面（L6）端口方向**：`edge-gap` 模板固定 `Orientation=Vertical, Layer Alignment=Upper`；
   L6 的参考平面在**上方**，需要 `Lower`（模板里加一个按层选择 alignment 的参数）；
2. **过孔建法**：绕开 pyaedt `create_via`，改用 EDB via API（或先"无孔 L1↔L6 直连"验证多信号层求解，再补孔）。

### 阶段 C：切换 W12 与角点表

- W12 改为"生成 layout → 导入 → 求解 → 打分"，manifest 的 `artifacts` 必含 layout JSON；
- 重跑 3 变体角点表 + 残桩/背钻 2 变体，数值与现表对比（容差同阶段 B）。
- **验收**：角点表 verdict 与现表一致；`check_all --no-smoke` 全绿；旧 builder 的 `creates_layout_geometry` 例外从审计里消失。

### 阶段 D：清理

- `build_diff_via_channel.py` → `maintenance`；`src/simads/hfss/layout.py` 的几何部分迁到 `tools/layout`（或改为只服务旧路径）；
- 例外表清空；更新 `PARAM_MODELING.md`（参数化口径从 "design variables" 改为 "spec + metadata.params"）。

## 7. 风险与对策

| 风险 | 影响 | 对策 |
|---|---|---|
| 3D Layout 表达不了差分过孔/背钻细节 | 阶段 B 对不上 | 先用 pyedb 直接构造 EDB（仍属代码生成）；EDB 原生支持堆叠/反焊盘/背钻 |
| 端口类型在 3D Layout 的 edge-gap 与 3D 波端口不等价 | S 参数偏差 | 端口在 HFSS 里建（本方案允许），对比两种端口配置 |
| 走线用 polygon 近似导致圆角/45° 差异 | 阻抗/回损偏差 | 生成器直接输出精确多边形（复用 `copy_board_geometry.py` 的轮廓做法） |
| 参数化口径变化（不再有 design variables） | 与旧目标文本冲突 | 阶段 C 同步改 `PARAM_MODELING.md` 与 ACCEPTANCE §11 的口径，并经你确认 |
| 版图文件与 AEDT 工程双份数据 | 版本漂移 | 版图文件入库、工程不入库（`LOG_CONVENTIONS.md` §2）；manifest 记录两者 sha256 |

## 8. 与门禁/日志的衔接

| 环节 | 门禁/记录 |
|---|---|
| 生成器 | `check_layout_contract.py`（W0 扩展） |
| 导入 + 求解 | W2/W12 的 `checks`；`runs/<run_id>/manifest.json` 的 `artifacts` 必含 layout JSON |
| 约束 | 审计 `layout-code-01 exceptions`（例外表逐项关闭） |
| 脚本登记 | `creates_layout_geometry` 标志：生成器为 false（它只写文件），导入器为 false，旧 builder 保留 true 直到阶段 D |
| 日志 | 阶段切换记入 `PARAM_ATTEMPT_LOG.md`；人工操作记入 `MANUAL_INTERVENTION_LOG.md` |

## 9. 待确认（需要决策后才能进阶段 B/C）

1. **参数化口径**：接受"参数在 spec/生成器，HFSS 里不再有 design variables"吗？
2. **版图载体**：差分过孔通道用 **EDB（pyedb）** 还是 **layout JSON**？（建议 EDB，3D Layout 原生）
3. **旧 builder 去留**：阶段 D 直接删 `build_diff_via_channel.py`，还是保留为 `maintenance` 对照工具？
4. **端口策略**：沿用现在的差分波端口（一个面 2 terminal），还是拆成 4 单端口后处理混合模？

## 10. 验收总判据（本方案完成的定义）

1. 生成器能对全部 5 个变体产出通过契约的版图文件；
2. 导入路径的 s4p 与现有模型在阶段 B 容差内一致；
3. W12 与角点表改用新路径后 verdict 不变；
4. 审计 `layout-code-01 exceptions` 为空（或只剩经批准的 `maintenance` 项）；
5. `check_all --no-smoke` 全绿，且 `PARAM_MODELING.md`/ACCEPTANCE 口径已同步。
