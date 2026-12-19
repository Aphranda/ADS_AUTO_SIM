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

## 6. 从原板核对过孔与走线

在仓库根目录用 PowerShell 执行。需要本地 PyEDB、Shapely 和 Matplotlib。

```powershell
$env:PYTHONPATH=".deps;src;."
$base="projects/dsp_cpwg_baseline/baseline_param"
$board=(Get-Content "$base/dsp_top_lanes_parametric.json" -Raw | ConvertFrom-Json).source
python tools/layout/extract_vias_parametric.py --aedb $board --all-vias --out .simads/board_vias_check.json
foreach($l in 'top','l4_art'){python tools/layout/param_model_lane.py generate --param "$base/dsp_${l}_lanes_parametric.json" --with-vias .simads/board_vias_check.json --out-layout ".simads/${l}_vias.json" --out-svg ".simads/${l}_vias.svg" --out-png ".simads/${l}_vias.png" --bend-radius-mm 0.5}
```

原板 7032 个实例包括 5092 个跨层、有圆钻孔的非引脚实例和 1940 个器件引脚。仅前者进入 vias。EDB 未报告已启用的背钻。参数里的默认背钻策略仅用于设计讨论，出图保留原板记录。

叠图按同网和层跨筛选。金色表示圆盘，白色表示钻孔，紫色虚线表示背钻直径投影。洋红圈表示圆盘与本层生成的同网走线存在间距。trace_gap_mm 为圆盘到走线多边形的最小非负间距，缺少圆盘时为 null。该检查不含器件焊盘、铺铜及其他层，不能判定电气通断。

以上命令的 TOP 结果为 44 个过孔中 26 个有间距，L4_ART 为 64 个中 2 个有间距。两层按网络分别统计，可能包含同一物理过孔。未指定 --with-vias 时保留原生成流程。

## 7. 走线面积审核

生成器默认保留原始中心线并按折线扩宽。旧版全局样条会使长直段过冲，复现旧图需显式指定 --corner-style allegro --curve spline。第 6 节默认 raw 模式下弯曲半径不生效。

```powershell
foreach ($l in 'top','l4_art') {
    python tools/layout/audit_lane_area.py --snapshot "$base/dsp_${l}_lanes_parametric.json" --layout ".simads/${l}_vias.json" --out ".simads/${l}_audit.json" --min-iou 0.95
}
```

以原始分段的 baseline_outline 为参考，审核实际导出的走线多边形。按层和网络合并同网铜箔，逐网计算交集、并集、缺铜、多铜面积。全层 IoU 为交集之和除以并集之和。保留端点和短桩差异，不纳入独立的焊盘、参考面和过孔。异网相交按网络对列出范围，面积取全部交叠区域的并集。

异网接触、整网无重合或逐网 IoU 低于指定阈值时写报告并返回 1。0.95 是试验阈值，省略 --min-iou 时不检查非零重合率的下限。结果不证明电气连通。

### 局部线宽筛查

报告 necks 按同网截面宽度的第 75 百分位作参考。沿原始中心线每隔至多 0.02 mm 取法向截面，连续至少 0.10 mm 收窄 4% 以上列为候选。4% 用于覆盖本板 7.54 mil 到 7.2 mil 的变宽区。按同位置生成宽度中位数与快照中位数比较，偏差在 ±5% 内记为 matched。无铜截面单列。该筛查只提示复核，不改变面积门禁。长距离线宽切换、弯道离散误差也可能触发，不能直接认定是焊盘 neck。未收录中心线的区域无法筛查。

## 8. 从 Allegro 原板重建走线（推荐）

使用第 6 节的环境变量、原板路径和过孔文件。需在 PATH 中提供 Cadence Extracta。程序在临时目录读取 BRD 副本，模板仅指定网络、差分关系和层信息。生成阶段不读取快照轮廓。

```powershell
$out = ".simads/cadence_neck"
python tools/layout/allegro_routes.py --board ($board -replace '\.aedb$','.brd') --template "$base/dsp_top_lanes_parametric.json" --template "$base/dsp_l4_art_lanes_parametric.json" --out-dir $out
if ($LASTEXITCODE) { throw "Extracta import failed" }
foreach ($l in 'top','l4_art') {
    python tools/layout/param_model_lane.py generate --param "$out/${l}_routes.json" --with-vias .simads/board_vias_check.json --out-layout "$out/${l}_native.json" --out-svg "$out/${l}_native.svg" --out-png "$out/${l}_native.png"
    if ($LASTEXITCODE) { throw "Generation failed for $l" }
    python tools/layout/audit_lane_area.py --snapshot "$base/dsp_${l}_lanes_parametric.json" --layout "$out/${l}_native.json" --out "$out/${l}_audit.json" --min-iou 0.98
    if ($LASTEXITCODE) { throw "Area audit failed for $l" }
}
```

每个 path_id 按实际线宽切分，编辑 routes 文件中的 width_mm 可以独立调整各区间。圆弧保留圆心、半径、方向及端点，导出多边形时以 0.2 µm 弦高目标离散。原生模式保留所有短段，不应用最短长度筛选。导出文件的 width_changes 记录变宽坐标和前后线宽。TOP 有 17 处、L4_ART 有 20 处。它们与审核中的扫描区间不一一对应。走线面积通过不代表焊盘或过孔连接通过。
