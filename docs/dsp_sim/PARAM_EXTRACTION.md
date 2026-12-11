# 参数化提取 → 参数化建模

Status: Active v0.1
Domain: DSP_SIM
Canonical: `docs/dsp_sim/PARAM_EXTRACTION.md`
Related: `tools/extract/extract_diff_pairs.py`、`config/projects/dsp_cpwg_baseline.json`、
`projects/dsp_cpwg_baseline/evidence/board_widths.json`
Last updated: 2026-12-12

## 1. 为什么做

基线已经把“单条直线”的口径固化了（Zdiff 99–101 Ω、SDD21 与 SCD21 的判据、收敛阈值）。
下一步要仿的**不是直线**，而是板卡上真实的核心差分支路：它们有弯折、有换层、有不等长。
所以先把真实几何**提取成参数**，再用参数化模型去扫。

## 2. 参数表（一个差分对一个记录）

| 字段 | 含义 | 来源 |
|---|---|---|
| `pair_id` | 差分对名（CL0…CL7、D1_TX*） | 网络名 |
| `p_net` / `n_net` | 正/负网络 | EDB |
| `layers` | 经过的层（TOP / L4_ART …） | `primitive.layer_name` |
| `width_mil` | 正/负线宽（中位） | `primitive.width` |
| `gap_mil` | 对间距（中线最近距离中位） | 中线点集；无点集时 `null` |
| `length_p_mm` / `length_n_mm` | 两条线的走线长度 | `area / width` |
| `length_mismatch_mm` | 对内不等长 | 上两者之差 |
| `segments` | 线段数（弯折/分段） | primitive 计数 |
| `vias` | 过孔数 | via primitive 计数 |

## 3. 命令

```powershell
$env:PYTHONPATH="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"
python tools/extract/extract_diff_pairs.py `
  --aedb D:\Work\ADS_AUTO_SIM\.simads\board\DSP_copy.aedb `
  --pairs "CL0,CL1,CL2,CL3,CL4,CL5,CL6,CL7" `
  --out projects/dsp_cpwg_baseline/evidence/diff_pairs_params.json
```

## 4. 验收

- 8 个 CL 对全部 `status=ok`；
- `width_mil` 与 `evidence/board_widths.json` 的实测一致（±0.1 mil）；
- `length_mismatch_mm` 合理（< 1 mm）；
- 若 `gap_mil` 为 `null`，在报告里显式标注“gap 需人工/几何测量”，不得默认填 10.5。

## 5. 当前状态（2026-12-12）

**阻塞**：移动硬盘 E: 掉盘，板卡 `.aedb` 暂不可读，提取工具已就绪但**尚未运行**。
已有的部分事实（宽度）在 `evidence/board_widths.json`：TOP 的 CL 对 10.0 mil、L4 的 CL_D 对 7.4 mil。

**解除条件**：E: 恢复后把 `.aedb` 拷到 `D:\Work\ADS_AUTO_SIM\.simads\board\`，跑 §3 命令即可。

## 6. 提取之后

1. 用 `pair_id` 生成参数化布局（直段 + 弯折 + 换层），复用 `tools/hfss/run_baseline_auto.py`；
2. 每个参数（w、gap、length、弯折数）做敏感性扫描（W4），产出对比表；
3. 结论只在“参数区间”上给，不给单点值。
