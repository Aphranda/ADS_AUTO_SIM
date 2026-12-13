# 参数化重建能力（线 + 过孔 → 模型 → 求解 → 扫描）

Status: Active v0.2
Last updated: 2026-12-13
Domain: DSP_SIM
Canonical: `docs/dsp_sim/PARAM_MODELING.md`
Related: `docs/dsp_sim/ACCEPTANCE.md` §11、`config/workflows.json` 的 `w12_param_channel`、
`projects/Diff_Via_Sim/model/diff_via_channel_spec.json`、`docs/diff_cpwg/00_DESIGN_PROPOSAL.md`
、`docs/dsp_sim/PARAM_ATTEMPT_LOG.md`

> 目标：**不从板上切一块**，而是把**线**和**过孔**都参数化，由 spec 重建 HFSS 3D 模型
> （design variables），再求解、导出、打分、做参数扫描。所有结论必须能追到"哪组参数 → 哪个 s4p"。

## 1. 能力链路

```
spec.json（参数）
  └─ tools/hfss/build_diff_via_channel.py   → HFSS 3D 模型（33 个 design variables）+ setup/sweep
       └─ tools/hfss/solve_param_channel.py → 求解 + 导出 s4p + run.json（含变量快照）
            └─ tools/workflows/run_param_channel.py → 多变体扫描表
                 └─ config/workflows.json: w12_param_channel（审计门禁覆盖）
```

重建记录：`projects/Diff_Via_Sim/rebuild/<tag>/build.json`（status + 变量表）、
`run.json`（求解时间、端口、变量快照）、`channel.s4p`。

## 2. 已参数化的量（33 个 design variable）

| 组 | 变量 | 说明 |
|---|---|---|
| 叠层 | `Cu_t`, `Die_h`, `Board_t` | 铜厚 / 介质厚 / 板厚（`Board_t=6*Cu_t+5*Die_h`） |
| 线 | `L_total`, `L_top`, `W_board`, `Trace_w`, `Trace_gap` | 总长 / 顶层段长 / 板宽 / 线宽 / 线间距（`Trace_gap=Pitch-Trace_w`） |
| 差分过孔 | `Via_r`, `Pad_r`, `Anti_r`, `Pitch`, `Via_x` | 钻孔半径 / 焊盘半径 / 反焊盘半径 / 对间距 / 过孔位置 |
| 地孔 | `Gnd_r`, `Gnd_pad`, `Gnd_dx`, `Gnd_dy`，`stitching.pitch_mm`/`count` | 地孔尺寸、相对偏移、缝合节距 |
| 环境 | `Air_m` | 空气盒边距 |

改任何一个 → 重跑 build 即得到新模型，**不需要手工改几何**。

## 3. 端口方案：必须支持"差分转单端"

DSP 侧是差分（100 Ω 一对），板上经常要**拆成两条 50 Ω 单端**去接连接器/测试点
（`docs/diff_cpwg/00_DESIGN_PROPOSAL.md` §2 的 A/B/C 段）。因此端口方案要分档：

| 方案 | 近端 | 远端 | 状态 |
|---|---|---|---|
| `diff-diff` | 1 个差分波端口 | 1 个差分波端口 | ✅ 已实现（本模型） |
| **`diff-se`** | 1 个差分波端口 | **2 个 50 Ω 单端波端口** | ⛔ 待实现（R88） |
| `se-se` | 2 个单端 | 2 个单端 | ⛔ 待实现（同一套代码路径） |

判据（`diff-se` 必须有）：

| 指标 | 门限 | 为什么 |
|---|---|---|
| SDD11 / SDD21 | ≤ -15 dB / ≥ -1.5 dB @20 GHz | 差分通道本身 |
| **SCD21（模式转换）** | ≤ **-22 dB** | 分叉不对称、地回流不连续最先在这里暴露 |
| 单端 S11 | ≤ -15 dB | 单端段的 50 Ω |
| 单端 Z0 | 50 ± 5 Ω | 连接器侧阻抗 |

> 即使只做 `diff-diff`，也要报 SCD21：差分端口测到的模式转换同样能反映"正负路不等长/地孔不对称"。

### 3.1 "差分端口"到底由哪几层组成（已逐层落实）

| 层 | 内容 | 现状 |
|---|---|---|
| 几何 | 一个波端口面覆盖两条线 → HFSS 自动给出 2 个 terminal（`port1_T1/T2`） | ✅ 已有（`_build_ports`） |
| 数据 | 导出的是 **terminal Touchstone**（每 terminal 一个端口），不是差分端口 | ✅ 已有 |
| 混合模 | 用标准变换从 terminal 数据算 SDD/SCD：`SDD11=0.5(S11-S12-S21+S22)`、`SCD21=0.5(S31+S32-S41-S42)` | ✅ 新增 `tools/score_channel_mixed_mode.py`（用 40 GHz 数据验证：Zdiff 100.46 Ω / SCD21 -35.6 dB，G3/G4/G5 PASS） |
| setup 声明 | HFSS 求解设置里的 "Differential Pairs" 域（pyaedt `get_solution_data(domain="Differential Pairs")`、`USE_DIFF_PAIRS` 上下文） | ⛔ 待接（R89）：不声明也能靠 terminal 导出 + 后处理得到同样结论，但报告里不能直接出 `S(Diff,Diff)` |

**结论**：差分结果链路已经可用（terminal 导出 + 显式配对 + 混合模），缺的是"在 setup 里声明差分对"这一步（R89），
它影响的是"能不能在 AEDT 报告里直接看 S(Diff,Diff)"，不影响数值结论。

## 3.2 已实现的 `diff-se` 模型

`projects/Diff_Via_Sim/rebuild/diff_se/`：`ports.scheme="diff-se"`，
近端 1 个差分波端口（2 terminals）、远端 **2 个 50 Ω 单端波端口**（各 1 terminal）：

| 端口 | y 范围 (mm) | sheet_match |
|---|---|---|
| port1（差分） | -1.610 … +1.610 | True |
| port2_p（单端） | 0.047 … 0.710 | True |
| port2_n（单端） | -0.710 … -0.047 | True |

单端面宽度 = `Trace_w + 2*Se_m`（`Se_m` 已进变量表，34 个变量），两面之间留 0.094 mm 不重叠。
评分用 `--pairs "1,2;3;4"`：SDD11/SDD21/SCD21 + 单端 S11/Z0 一起判（G3 同时要求差分 100±10 Ω 与单端 50±5 Ω）。

## 4. 命令

```powershell
$env:PYTHONPATH="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"

# 单次重建 + 求解（base spec）
python tools\hfss\build_diff_via_channel.py `
    --spec projects\Diff_Via_Sim\model\diff_via_channel_spec.json `
    --project projects\Diff_Via_Sim\rebuild\base\diff_via_channel.aedt `
    --out projects\Diff_Via_Sim\rebuild\base\build.json

python tools\hfss\solve_param_channel.py `
    --project projects\Diff_Via_Sim\rebuild\base\diff_via_channel.aedt `
    --s4p projects\Diff_Via_Sim\rebuild\base\channel.s4p `
    --out projects\Diff_Via_Sim\rebuild\base\run.json --cores 10

# 多变体扫描（W12）
python tools\workflows\run_param_channel.py `
    --variants "base:,anti32:via.anti_pad_radius_mil=32,pitch35:via.pair_pitch_mil=35" --cores 10
```

## 5. 验收映射（对应 `ACCEPTANCE.md`）

| 契约 | 本能力如何满足 |
|---|---|
| DSP-T02 | 端口数量/类型写入 `build.json` 的 `differential_pairs` 与 `run.json` 的 `ports` |
| DSP-T06 | spec 的 `solve.max_delta_s = 0.005`，builder 直接写进 setup |
| DSP-T07 | 端口类型 `wave`，0–38 GHz 全程波端口 |
| DSP-T08 | 通道 60 mm ≥ 45 mm，阻抗结论可引用 |
| DSP-T04 | run.json + s4p + score + receipt（下一步接 W6） |
| 审计 | `w12_param_channel` 已注册；审计新增 "parametric model" 检查（status ok 且变量数 ≥ 30） |

## 6. 当前状态与缺口

| 项 | 状态 |
|---|---|
| spec → 33 变量重建 | ✅（`rebuild/base/build.json`，elapsed 18 s） |
| 求解 + 导出 | 🔄 进行中（0–38 GHz、401 点、δs 0.005、自适应 19 GHz） |
| 扫描表 W12 | ✅ 已注册；首轮扫描待求解完成后跑 |
| `diff-se` 端口方案 | ⛔ R88：builder 需在单端侧建 2 个 50 Ω 波端口并输出 4 端口（2 diff + 2 SE） |
| 扫描结果可视化 | ⛔ 待做（复用 `tools/plot_param_heatmap_svg.py`，改为按变体画 Zdiff/SCD21） |

## 7. 仓库里的参数化建模资产（先复用，不重造）

| 项目 / 位置 | 参数化载体 | 能复用的是什么 |
|---|---|---|
| `projects/Diff_Via_Sim/` | `model/diff_via_channel_spec.json` + `simads/hfss/via_channel.py` | **本目标的主载体**：线 + 过孔 + 地孔全部 spec 驱动，33→34 个 design variables |
| `projects/dsp_cpwg_baseline/` | `layout/*.json`、`config/pipelines/*.json`、`candidates/` | 参数网格扫描（W4 `run_candidates.py`）、打分器、汇总表 |
| `tools/hfss/run_param_pair.py` | `--segments "20:0,10:90,20:0"` + w/s | 弯折/L 形走线参数化（含转角） |
| `tools/hfss/build_diff_via_pcb.py` | `projects/Diff_Via_Sim/pcb/*` | 6 层 PCB 版（另一套过孔/反焊盘参数） |
| `projects/diff_cpwg_tlf50/` | `config/projects/diff_cpwg_tlf50.json` | 差分→2×50 Ω 单端 + 连接器的端口/判据范例 |
| `projects/TX_band1_RO4350/`、`bfp_*`、`pixel_qr_*`、`hfss_sma_connector/` | `config/pipelines/*.json` | 参数扫描 + 候选打分 + 汇总的成熟套路（结构不同，流程可抄） |

## 8. 分级：现在只是"基线建模"（S1），离"真实线路参数"还有一段

**结论先说**：当前差分线与单端线模型都只能算 **S1 基线建模**——参数化是真的，但几何是理想化的
（直线、无连接器段、无反焊盘细节）。要成为"完整真实参数"的 S2，还差连接器段与路径/拐点。

| 阶段 | 内容 | 状态 |
|---|---|---|
| **S1 基线建模** | 直线差分对 / 单端对，参数化（w、s、长度、钻孔/焊盘/反焊盘/对间距/地孔），可重建、可求解、可打分 | ✅ 已完成（`rebuild/base`、`rebuild/diff_se`） |
| **S2 真实参数建模** | 用板卡真实参数：连接器段（TOP 焊盘 + 4 个连接器过孔）+ 实际路径（段长/朝向/拐点）+ 反焊盘/回流孔 | ⛔ 待实现（R90） |

### 8.1 已经提取到的"真实参数"（S2 的输入）

`tools/extract/extract_lane_params.py` 从 1:1 板卡副本（`layout/lane_goldens/*_golden_layout.json`）
直接读：端口位置与朝向、走线多边形、TOP 焊盘、连接器过孔。

| lane | nets | 走线段数 | 线宽 |
|---|---|---|---|
| TX1_HTX1 | 2 | 1（直线，83.6°/83.84°） | 0.188 mm |
| TX2_HTX2 / TX4 / TX6 / TX8 | 2 | 1 | 0.2469 mm |
| TX3 / TX5 / TX7 | 2 | 1 | 0.188 mm |

**8 条 lane 全是单段直线（无拐点）**，每个 net 2 个连接器过孔（共 4 个），
所以对这批 lane 来说"拐点"不是问题，**连接器段才是 S2 的主要缺口**。
证据：`evidence/lane_*_params.json`（每 lane 一份，含 `path_segments`、`bend_points`、`pad_bbox_mm`、`vias`）。

### 8.2 线条是"光滑"的，不是多段直线拼接（已犯过的错）

板上的走线是**连续光滑曲线**（圆弧过渡 / 圆角 45°），不能当"多段直线"建模，也不能用
Douglas-Peucker 多段直线去拟合——这会凭空造出拐点。做法改成 **line + arc 元素**：

`tools/extract/trace_centerline.py` 用"栅格化 → 距离变换 → 主轴分箱取质心 → 曲率分段 →
直线/圆弧拟合（Kasa 圆拟合）"提取中心线，输出
`elements_line_arc = [{"type":"line","length_mm":...,"heading_deg":...},
{"type":"arc","radius_mm":...,"angle_deg":...,"arc_length_mm":...}]`。

**自检（先证明算法对，再用于板卡数据）**：用已知几何的合成线条测试——
直 188 µm@83.6°、直 200 µm@90°、line-arc(R=1.0 mm)-line 90°：

| 用例 | 恢复宽度 | 恢复朝向 | 结论 |
|---|---|---|---|
| 直 188 µm @83.6° | 197 µm | 83.6° | PASS |
| 直 200 µm @90° | 200 µm | 90.0° | PASS |
| line-arc(R1.0)-line 90° | 201 µm | 89.7°，检出 arc R=1.07 mm | PASS |

跑板卡 TX1 真实多边形：宽度 200 µm（面积/长度法 188.7 µm，偏高 6%），
线+弧总长 23.4 mm（与 23.3 mm 一致），但分解出的元素呈"弧-直线-弧-直线-弧"
而非期望的单段 83.6° 直线——说明该多边形**不是等宽纯 stroke**（末端有 fan-out 加宽），
需要先剔除焊盘/扇出区再做拟合。记为 R91。

## 9. 打通闭环（20 mm S1 快跑）


ebuild/quick/（2x10 mm、0-10 GHz/21 点、6 passes、ds 0.005、36 变量）：
**build ok + validation True -> 求解 123 s -> s4p 16 553 B -> 混合模打分**。

| 指标 | 值 | 门 |
|---|---|---|
| Zdiff 均值 / 最小 | 95.67 / 81.82 ohm | G3 PASS |
| SDD11 最差 | -19.87 dB | G4 **PASS** |
| SDD21 @10 GHz | -0.23 dB | G4 **PASS** |
| SCD21 最差 | -63.83 dB | G5 **PASS** |

判读：20 mm 短线 + L1->L6 过孔过渡，回损与模式转换都压在门限上；SCD21 -9.7 dB 说明
**过孔过渡不对称**（地孔只连 L2-L5、两条线分处 L1/L6），是 S1 快跑模型的固有缺陷，
不是打分器配对问题（配对换成 1,4;2,3 结果不变）。

### 9.1 必须先修的一个建模缺陷：实体相交

首轮 base 模型求解 14 m 49 s 后**导出失败**，AEDT 日志给出根因：
`Parts plane_L3 and gnd_barrel_mp intersect`、`Parts trace_L6_b and pad_L6_b intersect` 等 10 条，
导致扫频/导出不可用。修法：布尔阶段按"导体组"做 **unite**（信号：trace + barrel + pads + connector pad；
地：4 个 plane + 4 个地孔 + 地盘），并把端口参考面名字重映射到 unite 后幸存的实体名
（否则 `AutoIdentify portN` 失败）。修完后 20 mm 模型 validation_check = True、相交告警 0 条、导出正常。

## 10. 角点表（W12 实跑，20 mm S1，3 变体）

`tools/workflows/run_param_channel.py --spec rebuild/quick/spec.json --variants "base:;anti32:via.anti_pad_radius_mil=32;pitch35:via.pair_pitch_mil=35"`
→ `runs/param_channel_sweep.json`（**verdict PASS，3/3 solved，469 s**）。

| 变体 | 覆盖 | Zdiff 均值 (Ω) | Zdiff 最小 (Ω) | SDD11 (dB) | SDD21@10 GHz (dB) | SCD21 (dB) |
|---|---|---|---|---|---|---|
| base | 标称 | 95.67 | 81.82 | -19.87 | -0.23 | -63.83 |
| anti32 | 反焊盘 28.5→32 mil | 96.12 | 78.85 | -18.42 | -0.24 | -56.95 |
| pitch35 | 对间距 29.8→35 mil | 96.23 | 75.93 | -17.07 | -0.26 | -62.75 |

图：`results/fig_corner_table.svg`（红色虚线为门限）。

判读：

1. **Zdiff 对两个角点不敏感**（-0.5 Ω / -1.4 Ω），说明差分阻抗主要由线宽/间距决定，反焊盘与过孔对间距影响的是局部；
2. **Zdiff 最小值明显恶化**（85.3 → 81.7 → 79.0 Ω），也就是过孔过渡处的阻抗凹陷随反焊盘/间距变大而变深；
3. SCD21 全部在 -10 dB 量级、SDD11 全部 -11 dB 量级 → **G4/G5 不过**，与 §9 的结论一致（20 mm 短线 + 不平衡过孔过渡），
   不是参数扫错了，而是这个结构本身需要 S2（真实 fan-out）或更长的线才谈得上门限。
4. 角点表的用途已经成立：**同一闭环下改参数 → 重建 → 求解 → 打分 → 出表**，用时 7.8 min/3 变体。

### 8.3 中心线提取的当前准确度（R91 未关）

- 合成线条自测通过（宽度 / 朝向 / 圆弧半径都恢复）。
- 真实 TX1 多边形（2077 个顶点）：主轴方向正确（83.84°，端口朝向 83.6°），
  但提取出的中心线**不是直的**：对全部中心线点做直线拟合，残差 max **1.06 mm** / mean 0.55 mm。
- 面积校验表明它不是"多点覆盖"（4.42 mm² ≈ 23.4 mm × 0.1887 mm），所以问题在
  **栅格化/质心**这一步：2077 点里含大量圆弧近似点，逐边 even-odd 判交会把相邻重复顶点
  重复计数，掩膜被系统性拉弯。
- 下一步（R91）：先对多边形做顶点简化（去重 + 容差 1 µm 的共线合并）再栅格化，
  或改用"两条边界链配对取中点"的算法；判据：中心线直线拟合残差 max ≤ 10 µm。

### 9.2 资源事实：HFSS 3D 扫频是 MPI 分频并行（本机 32 GB 的边界）

- 60 mm 模型的 0–38 GHz/401 点扫频由 hydra_pmi_proxy 拉起 **6 个 hf3d 进程**（"按频率分布"），
  每进程 ~4 GB → 合计 ~24 GB；本机 32 GB，已被压到边界，求解变慢、更容易在导出阶段失败。
- 之前 base 模型"求解 14 m 49 s 后导出失败"，除了实体相交，还有这一层内存压力。
- 处置：
un_param_channel.py 新增 --preclean（先 	askkill ansysedt.exe，清掉失败构建残留的
  AEDT 会话——曾经一次留下 5 个，每个都占许可和核）；后续在 32 GB 机器上把扫频点降到 ≤41 或
  限制 MPI 并行度，避免 6×4 GB 的峰值。


## 11. 更正：混合模导出被当成单端端子算了（R92）

上一轮 §9/§10 的数字（SDD11 -11.75 dB、SCD21 -9.68 dB）是**口径错误**，不是模型差。
原因：builder 在 setup 里**已经声明了差分对**（`_define_differential_pairs`），AEDT 导出的
Touchstone 头就是混合模端口：

```
! Port[1] = Diff_port1   ! Port[2] = Comm_port1
! Port[3] = Diff_port2   ! Port[4] = Comm_port2
```

我把这个文件当成"terminal 数据"，又套了一遍 terminal->mixed-mode 变换，等于把已混合模的数据
再混合一次。正确读法：`SDD11 = S(Diff1,Diff1)`、`SDD21 = S(Diff2,Diff1)`、`SCD21 = S(Comm2,Diff1)`。

打分器现在会自动识别（端口名含 Diff/Comm 就走直接读取），并按新口径重算了所有历史数据：

| 数据 | Zdiff 均值 | SDD11 | SDD21 | SCD21 | 判定 |
|---|---|---|---|---|---|
| 20 mm base | 95.67 Ω | -19.87 dB | -0.23 dB | -63.83 dB | **PASS** |
| 20 mm anti32 | 96.12 Ω | -18.42 dB | -0.24 dB | -56.95 dB | **PASS** |
| 20 mm pitch35 | 96.23 Ω | -17.07 dB | -0.26 dB | -62.75 dB | **PASS** |
| **50 mm baseline** | **97.59 Ω** | **-17.95 dB** | **-0.99 dB @20 GHz** | **-45.30 dB** | **PASS** |

结论随之改变：**S1 参数化通道本身就满足 G3/G4/G5**，之前"G4/G5 不过是因为过孔不对称"的判断是错的。
角点趋势仍成立：Zdiff 最小值随反焊盘/对间距变大而下降（81.8 → 78.9 → 75.9 Ω）。

50 mm 基线（`rebuild/baseline50/`，0.05–20 GHz、41 点、8 passes、δs 0.005、求解 195 s）：
Zdiff 97.59 Ω、SDD11 -17.95 dB、SDD21 -0.99 dB @20 GHz、
SCD21 -45.3 dB —— 满足 DSP-T08（≥45 mm），可作为可引用基线。

## 12. 弯折（bend）：为什么这一版先拒绝，而不是硬做（R93）

目标的"线…弯折"一项本轮尝试过，但**故意留成未实现**，而不是给一个会短路的模型：

| 方案 | 结果 |
|---|---|
| 侧向 dogleg（两条线一起平移 bend_mm，用竖直 jog 在过孔处接回） | **几何上会短路**：a/b 两条线的 jog 落在同一 x 列、y 区间重叠（a: -0.378→0.622，b: 0.378→1.378），两条网络的铜在过孔列相交 |
| 真正的 90° 转角（走线方向改变：转角后两条线在 x 方向分开 ±pitch/2，端口面朝 +y） | 需要新的几何生成 + **端口的朝向与参考面**跟着转（现在是 XZ 面朝 +x），是新的建模路径，不是一个参数 |

因此 line.bend_mm != 0 现在会抛 NotImplementedError 并说明原因，直连模型（bend=0）不受影响（49 个实体，构建/求解/打分全部照旧）。

R93 的验收判据（下一轮）：弯折模型 SDD21 ≥ -1 dB @10 GHz 且 SCD21 ≤ -22 dB，
中心线直线拟合残差 ≤ 10 µm（配合 R91），且转角处两网络铜不接触（用 min_distance 检查）。

### 12.1 另外两条"现成弯折工具"的实测结论

| 工具 | 结果 |
|---|---|
| un_param_pair.py --segments "8:0,6:45,8:0"（45°，标称 w/s） | 能建能解（94 s），端口也建出来了（4 个单端，端面朝 +x），但导出后 **SDD11 ≈ 0 dB、SDD21 -74 dB** → 端口与走线实际没接上（开路），该路径当前不能作为弯折证据 |
| 通道 builder 的侧向 dogleg | 几何短路（见上表），已拒绝 |

结论：弯折要真正可用，必须**一起解决三件事**——转角几何（两条线在 x 方向分开 ±pitch/2）、
端口朝向（朝 +y 的 XZ 面 + 对应参考面）、以及端面与走线端点的连接验证（ValidateCircuit），
这三件都做完才算 end 可参数化。R93 保持 OPEN。

## 13. 残桩（stub）/ 背钻：参数已落地，电学验证被端口挡住（R94）

新增参数：line.bottom_layer（4/5/6）与 ia.backdrill_mm，stub 长度按下式计算并写进 build.json：

`stub_mm = z(bot_layer 底面) - z(L6 底面) - backdrill_mm`

| 配置 | stub_mm | 构建 | 求解 |
|---|---|---|---|
| bottom_layer=6（标称直连） | 0.000 | ok / validation True | ok（历史 20 mm、50 mm 数据） |
| bottom_layer=4 | **0.640** | ok / validation True | **fail** |
| bottom_layer=4 + backdrill 0.6 | 0.040 | ok / validation True | **fail** |

L4 变体求解失败的两个原因（AEDT 日志）：

1. `Port refinement ... Terminal port2_T1 on port port2 contains a non-conducting edge`
   —— 端口面（现在在 L4）与走线端面的贴合方式不对，需要像 R93 那样**按层重建端口面/参考面**；
2. `Parts plane_L2 and trace_L1_a intersect`
   —— 信号铜（L1 + 过孔柱到板底）与 L2 地平面在反焊盘处仍有重叠，L4 拓扑下反焊盘高度/位置需要重算。

结论：残桩参数本身可用（几何与 stub_mm 元数据都正确，标称 L6 路径零回归：status ok、solids 9、validation True），
但**L4 残桩案例要出电学结论，得先解决端口面与反焊盘**，与 R93 是同一类工作。R94 保持 OPEN。

## 14. 残桩参数已通过电学验证（R94 关闭）

L4 变体之前解不出来的两个原因都已修掉：

1. **平面开槽**：底层走线在 L4 时与 plane_L4 同层，新增 clear_L{layer}_{tag} 槽（走线 + 0.1 mm 余量）从该平面减掉，
   Parts plane_L4 and trace_L6_a intersect 消失；
2. **表达式覆盖了数值**：drill_/barrel_ 的符号表达式写死 height: "Board_t"、origin: z11，
   所以 ia.backdrill_mm 只改了数值、实际实体仍是全长过孔（两次 s4p 哈希不同但指标一模一样就是这个原因）。
   已改为 height: "Board_t-Bd"、origin: "z11+Bd"，变量表新增 Bd。

实测（20 mm，0.05–30 GHz，21 点，6 passes，L4 底层走线）：

| 变体 | stub | Zdiff 均值 | SDD11 | SDD21@20 GHz | SDD21 最小 | SCD21 最差 |
|---|---|---|---|---|---|---|
| stub064 | **0.640 mm** | 84.45 Ω | -7.58 dB | -1.39 dB | -1.74 dB | **-27.2 dB** |
| backdrilled | **0.040 mm** | 78.71 Ω | -7.83 dB | -1.13 dB | -1.35 dB | **-41.3 dB** |

几何侧证：信号铜 z 范围 -1.6358→0（stub）vs -1.0358→0（背钻 0.6 mm）。

判读：**背钻 0.6 mm 把 SCD21 改善 14.1 dB（-27.2 → -41.3）**，SDD21 改善 0.26 dB，
代价是 Zdiff 从 84.5 掉到 78.7 Ω（残桩原本在做过孔阻抗补偿）。这条曲线正是"残桩参数"应有的样子。

## 15. 目标状态矩阵（	ools/workflows/param_objective_status.py，从磁盘产物读，不靠文档）

``
requirement                            ok   evidence
spec -> design variables               PASS 37 variables, 49 solids
solve+export straight 20 mm            PASS 123.3 s, 16553 B
solve+export near-50 mm baseline       PASS 194.8 s, 30817 B
solve+export stub 0.64 mm (L4)         PASS 165.6 s, 16392 B
solve+export back-drilled 0.04 mm      PASS 157.6 s, 16453 B
score 50 mm                            PASS SDD11 -17.95 / SDD21 -0.99 / SCD21 -45.3 / Zdiff 97.59
score 20 mm                            PASS SDD11 -19.87 / SDD21 -0.23 / SCD21 -63.8 / Zdiff 95.67
sweep anti-pad/pitch                   PASS 3/3 solved
sweep stub/backdrill                   PASS 2/2 solved
workflow registered                    PASS config/workflows.json (w12_param_channel)
audit gate                             PASS 193 checks
bend (90 deg corner)                   OPEN R93：转角几何 + 转角端口面
stub / back-drill                      PASS 0.64 -> 0.04 mm，SCD21 -27.2 -> -41.3 dB
``

除"弯折"外全部有产物级证据；弯折两次尝试都失败并已写入 §12（侧向 dogleg 短路、现成折线工具开路），
R93 的验收条件已列明。

## 16. 参数化建模的图（	ools/plot_channel_svg.py / 	ools/plot_stub_compare_svg.py）

| 图 | 内容 |
|---|---|
| ebuild/quick/fig_channel_20mm.svg | 20 mm 直连通道：plan（L1 蓝 / bottom 红 / 焊盘黄 / 地孔绿）+ 连接器放大 + 侧视（叠层内走线位置） |
| ebuild/stub064/fig_channel_stub064.svg | L4 残桩 0.640 mm：侧视可见过孔柱一直打到板底 |
| ebuild/backdrilled/fig_channel_bd.svg | L4 背钻 0.6 mm（残桩 0.040 mm）：信号过孔柱提前结束，地孔仍到底 |
| ebuild/stub064/fig_stub_compare.svg | 残桩 vs 背钻的 SDD21 / SCD21 曲线（混合模端口直接读） |

作图口径（避免踩过的坑）：

1. **用 plan 而不是 AEDT 回读**：布尔 unite 之后，回读 bbox 会把"走线+过孔"合成一个跨全叠层的方块，
   侧视会画成一整块红色。为此 builder 增加 --plan-only，输出 plan_solids（逐个实体的计划 bbox）；
2. plan 视图的 y 范围只取铜（±1.47 mm），不再被 ±13 mm 的空气盒压扁；
3. 曲线图自动识别混合模端口（Diff_port*/Comm_port*），不再套用单端端子的变换。
