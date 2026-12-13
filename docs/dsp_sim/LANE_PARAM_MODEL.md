# 差分线 1:1 参数化模型（已确认为正式口径）

Status: Active v1.0
Domain: DSP_SIM
Date: 2026-12-13
Related: `docs/dsp_sim/TODO.md`、`tools/layout/extract_lane_parameters.py`、
`tools/layout/render_lane_params_svg.py`、`tools/layout/rebuild_lane_reference_layout.py`

## 1. 口径

"参数化"= 每条差分线能用一组参数**1:1 重绘**出原始铜箔，而不是重画一张示意图。
参数集必须来自真实版图（EDB / 原始 BRD 导入件），不允许拟合或近似。

## 2. 参数集（每对一份）

```json
{
  "pair": "HTX1",
  "layer": "TOP",
  "width_mm": 0.2469,
  "gap_mm": 0.30,
  "length_mm": 24.8,
  "segments": [
    {"net": "HTX1+", "side": "P", "width_mm": 0.2469,
     "outline": [[x, y], ...], "bbox_mm": [x0, y0, x1, y1]},
    {"net": "HTX1-", "side": "N", "width_mm": 0.2469, "outline": [[x, y], ...]}
  ],
  "references": ["L2_GND"]
}
```

| 字段 | 来源 | 用途 |
|---|---|---|
| `segments[].outline` | EDB 图元 `points()`（精确多边形） | 填充即 1:1 重绘 |
| `segments[].width_mm` | `prim.core.width`（如 `9.72mil`） | 阻抗计算 / 重建轮廓 |
| `gap_mm` | P/N 轮廓最小距离 | 差分阻抗 |
| `length_mm` | P 侧轮廓周长/2 | 损耗、偏斜 |
| `references` | 按层规则重建（见 §3） | 参考平面 |

## 3. 参考层规则（重建，不提取）

| 信号层 | 同层共面地 | 重建参考平面 |
|---|---|---|
| TOP | TOP 上的共面地 | **L2_GND** |
| L4_ART（内层） | L4_ART 共面地 | **L3_GND + L5_GND** |
| L6_SIG | L6_SIG 共面地 | L5_GND + L7_GND |
| BOTTOM | BOTTOM 共面地 | L7_GND |

## 4. 工具链

```powershell
# 1) 提取参数（读 EDB，不启 AEDT）
python tools/layout/extract_lane_parameters.py \
  --aedb "<板>.aedb" \
  --params projects/dsp_cpwg_baseline/evidence/board_param_layout.json \
  --exclude-pairs DIFFPAIR1,DIFFPAIR21,DIFFPAIR24,DIFFPAIR25 \
  --out-dir projects/dsp_cpwg_baseline/layout/lanes_param

# 2) 从参数 1:1 重绘（不读 EDB）
python tools/layout/render_lane_params_svg.py \
  --param projects/dsp_cpwg_baseline/layout/lanes_param/dsp_top_lanes_param.json \
  --out-svg .../board_diff_pairs_TOP_from_params.svg --out-png .../board_diff_pairs_TOP_from_params.png

# 3) 生成带重建参考面的 layout JSON（可进 HFSS 3D Layout）
python tools/layout/rebuild_lane_reference_layout.py --aedb "<板>.aedb" \
  --params ... --out-dir projects/dsp_cpwg_baseline/layout/lanes_rebuilt --out-svg ...
```

## 5. 当前结果

| 层 | 对数 | 段数 | 总长 | 实测线宽 | 参考 |
|---|---|---|---|---|---|
| TOP | 32 | 92 | 432.2 mm | 0.2362 / 0.2469 / 0.2540 / 0.2667 mm | L2_GND |
| L4_ART | 16 | 69 | 521.5 mm | 同上 | L3_GND + L5_GND |

产物：`layout/lanes_param/*.json`、`evidence/diff_pairs_by_layer/board_diff_pairs_{TOP,L4}_from_params.{svg,png}`。

## 6. 下一步（待做）

1. **改线宽自动重建轮廓**：以 `width_mm` 为参数，从轮廓反算中心线再按新宽度生成多边形
   （`core.center_line` 在部分图元上会卡住，需按图元类型分批/限时提取）；
2. 参数集 → layout JSON → HFSS 3D Layout 求解，回填 SDD21/Zdiff；
3. 参数扫描（width/gap）与 95 Ω 目标的对齐。
