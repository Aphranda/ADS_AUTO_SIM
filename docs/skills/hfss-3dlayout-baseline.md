# Skill：HFSS 3D Layout 基线建模 → 求解 → 导出

Status: Active v1.0
Domain: SKILL
Canonical: `docs/skills/hfss-3dlayout-baseline.md`
Related: `src/simads/hfss/layout_ops.py`、`tools/hfss/run_baseline_auto.py`、`tools/hfss/smoke_hfss3dlayout.py`
Last updated: 2026-12-12

## 何时用

需要在 3D Layout 里建一条 CPWG 基线并把 S 参数拿回来时。

## 一条命令

```powershell
$env:PYTHONPATH="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"
$env:ANSYSEM_ROOT261="D:\Hardware\ANSYS\ANSYS Inc\v261\AnsysEM"
python tools/hfss/run_baseline_auto.py --mode diff --length 50 --w-mil 8.5 --s-mil 10.5 `
  --g-mil 10 --fmax 10 --points 5 `
  --s4p projects/dsp_cpwg_baseline/results/x.s4p `
  --out projects/dsp_cpwg_baseline/runs/x.json
```

`--mode se` 是单线 2 端口，`--mode diff` 是差分 4 端口。

## 顺序（不要改）

1. 会话：`layout_ops.open_layout(...)`（内部走 `simads.hfss.session`，带锁 + reaper）；
2. 叠层：`apply_stackup(app, config/stackups/TU933P_2L_TOP.json)`；
3. 参考地画在 **L2**，不要画在 TOP（TOP 整板矩形会压在走线上，端口解退化）；
4. 走线 + 共面地条带（只在差分对外侧，中间放不下就留空）；
5. 端口：`add_pin_ports`（TOP→L2 的竖直 pin port）；
6. `add_setup_sweep("S20", fmax, points)` → `save_project()`；
7. `solve()` → **再 save 一次**（脏工程关闭会卡在 CloseProject）→ `export()`；
8. 每步 `flush()` 证据 JSON（挂起时还能看到到哪一步）。

## 坑（都踩过）

| 现象 | 原因 | 处置 |
|---|---|---|
| 4 端口只建出 3 个 | edge port 在镜像走线上编号不确定 | 用 pin port |
| solve 只有 3~4 s | 端口无效 / 几何重叠 | 判 `solve_s < 30` 为假求解 |
| 导出报 `ExportNetworkData` | 4 端口 + 未 save 就导出 | `stable_export_touchstone` + 先 save |
| 关闭时挂死、无任何输出 | JSON 写在 release 之后 | 每阶段 flush，release 放最后 |
| `setup.props["MaximumPasses"]` 不生效 | 3D Layout 用 AdaptiveSettings 层级 | 不设，用默认 |

## 验收

```powershell
python tools/hfss/smoke_hfss3dlayout.py   # 应 PASS，solve > 30 s，s2p 有字节数
```
