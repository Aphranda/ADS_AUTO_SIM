# 差分对分层图（DSP 板）

来源：`D:\Work\DSP\Data\800G_87803_1291434\800G_87803_1291434-24.1.aedb`（原始 BRD 导入的 EDB，8 层）
提取方式：pyedb 只读打开 EDB，按 `evidence/board_param_layout.json` 的差分对过滤，**未启动 AEDT**

| 文件 | 内容 |
|---|---|
| `board_diff_pairs_TOP.svg` / `.png` | **TOP 层**差分对：39 对 / 96 图元 |
| `board_diff_pairs_L4.svg` / `.png` | **L4_ART 层**差分对：16 对 / 55 图元 |

两图都：板框 100 × 222 mm、浅灰底、**P 实线 / N 虚线**、单层内按对渐变配色、图例带层名。

已排除的非核心碎片（用户确认）：`DIFFPAIR1`、`DIFFPAIR21`、`DIFFPAIR24`、`DIFFPAIR25`。

## 重新生成

```powershell
$env:PYTHONPATH="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"
& D:\Aphranda\Python\python.exe -u tools\layout\render_edb_core_pairs_svg.py `
  --aedb "D:\Work\DSP\Data\800G_87803_1291434\800G_87803_1291434-24.1.aedb" `
  --params projects\dsp_cpwg_baseline\evidence\board_param_layout.json `
  --exclude-pairs "DIFFPAIR1,DIFFPAIR21,DIFFPAIR24,DIFFPAIR25" `
  --only-layer TOP `
  --svg projects\dsp_cpwg_baseline\evidence\diff_pairs_by_layer\board_diff_pairs_TOP.svg `
  --png projects\dsp_cpwg_baseline\evidence\diff_pairs_by_layer\board_diff_pairs_TOP.png
```

把 `--only-layer TOP` 换成 `--only-layer L4_ART`、输出名换成 `board_diff_pairs_L4.*` 即得另一张。

## 相关

- 全部差分对（单图、48 对）：`../board_all_diff_pairs.svg`
- 多层制造图（含完整参考平面，8 个面板）：`../board_layers.svg`
- 按 PHY（BCM87803 U5）口径的 16 条 lane：`../board_phy_lanes.svg`
- 真实几何 + 重建参考面的 layout JSON：`../../layout/lanes_rebuilt/`
