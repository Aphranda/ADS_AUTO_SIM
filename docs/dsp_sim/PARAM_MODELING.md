# 参数化重建能力（线 + 过孔 → 模型 → 求解 → 扫描）

Status: Active v0.2
Date: 2026-12-12
Domain: DSP_SIM
Related: `docs/dsp_sim/ACCEPTANCE.md` §11、`config/workflows.json` 的 `w12_param_channel`、
`projects/Diff_Via_Sim/model/diff_via_channel_spec.json`、`docs/diff_cpwg/00_DESIGN_PROPOSAL.md`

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
