# 参数化建模基准（baseline_param）

Status: Active v1.0
Domain: DSP_SIM
Date: 2026-12-13
性质：**这是 DSP 差分线参数化建模的正式基准**。其余历史产物已归档到 `../archive/`。

## 1. 基准内容

| 文件 | 说明 |
|---|---|
| `dsp_top_lanes_parametric.json` | TOP 层参数（中心线 + profile 拟合宽度 + 参考层 L2_GND） |
| `dsp_l4_art_lanes_parametric.json` | L4_ART 层参数（参考层 L3_GND + L5_GND） |
| `dsp_top_param_layout.json` | TOP 层生成品（96 个铜箔多边形） |
| `dsp_l4_art_param_layout.json` | L4_ART 层生成品（55 个铜箔多边形） |
| `board_diff_pairs_TOP_parametric.svg/.png` | TOP 层参数化出图 |
| `board_diff_pairs_L4_parametric.svg/.png` | L4_ART 层参数化出图 |
| `report_top_profile.json` / `report_l4_art_profile.json` | 收敛报告（profile 度量） |
| `MANIFEST.json` | 每个文件的 sha256 + 指标快照 |

## 2. 基准指标（偏移剖面度量，PM-14 正式口径）

| 层 | 段数 | p50 | p90 | p99 | max | 判定 |
|---|---|---|---|---|---|---|
| TOP | 80 | 0.34 µm | 2.28 µm | **3.37 µm** | **3.37 µm** | PASS |
| L4_ART | 51 | 0.55 µm | 1.66 µm | **2.48 µm** | **2.74 µm** | PASS |

判据：`p99 ≤ 10 µm` 且 `max ≤ 20 µm`（焊盘区/邻网铜按 `band = 1.0×w/2` 限幅、两端 1.0 mm 裁切）。

## 3. 复现

```powershell
$env:PYTHONPATH="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"

# 1) 参数 -> 几何 + 出图
python tools/layout/param_model_lane.py generate `
  --param projects/dsp_cpwg_baseline/baseline_param/dsp_top_lanes_parametric.json `
  --out-layout projects/dsp_cpwg_baseline/baseline_param/dsp_top_param_layout.json `
  --out-svg projects/dsp_cpwg_baseline/baseline_param/board_diff_pairs_TOP_parametric.svg `
  --out-png projects/dsp_cpwg_baseline/baseline_param/board_diff_pairs_TOP_parametric.png `
  --curve polyline

# 2) 回归校验（必须 PASS）
python tools/layout/fit_widths_profile.py `
  --param projects/dsp_cpwg_baseline/baseline_param/dsp_l4_art_lanes_parametric.json `
  --json projects/dsp_cpwg_baseline/runs/param_vs_snapshot_l4_art_profile.json
```

门禁：`python tools/workflows/check_all.py --no-smoke`（含 `w17` 的 PM-14 硬判据、`w18` 度量自检）。

## 4. 基准的含义与边界

- **基准**指"参数化生成的 DSP 差分线几何"，用于后续仿真、优化、回归对比的**参照物**；
- 参数文件里**不含几何多边形**（只有中心线、宽度、参考层），几何由生成器计算 → 符合 PM-01/PM-13；
- 口径边界：焊盘区与邻网铜按带宽限幅排除；若要做"含焊盘全量比较"，需另行定义（历史结论见 `docs/dsp_sim/PARAM_ATTEMPT_LOG.md` 第 100–111 行）。

## 5. 归档

`../archive/` 收存了被本基准取代的历史产物（非参数化出图、旧度量报告、实验布局），清单见 `../archive/MANIFEST.json`。
