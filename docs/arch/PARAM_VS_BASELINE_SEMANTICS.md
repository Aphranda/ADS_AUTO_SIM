# 参数化 vs 基线：稳定语义

Status: Active v1.0
Domain: ARCH
Date: 2026-12-13
Related: `docs/dsp_sim/LANE_PARAM_MODEL.md`、`tools/workflows/audit_param_semantics.py`、`docs/arch/ARCH_LAYOUT_CODE_CONSTRAINT.md`

## 0. 为什么要有这份文档

同一批脚本里，"参数化"曾被用来指三件不同的事：

1. 把真实版图**抓出来存成 JSON**（其实是快照）；
2. 按 width/gap/length **生成**几何（真参数化）；
3. 从参数文件**重绘** SVG（只是渲染）。

三者混用导致"参数文件"里塞的是几何、"参数化脚本"其实在提取。本文把词义固定下来，并给出可执行的审查规则。

## 1. 术语（唯一释义）

| 术语 | 定义 | 本质 |
|---|---|---|
| **基线 (baseline)** | 对现状的一次**只读快照**：几何、实测宽/间距/长度、参考层。来源于提取（EDB / BRD 导入件 / 实测），**不由参数生成**。 | 标尺 |
| **参数模型 (parametric model)** | 一组**参数**（中心线路径、width、gap、layer、refs）加上一个**生成函数**，能产出几何；改参数即改几何。 | 函数 |
| **参数文件 (parameter file)** | 参数模型的可序列化形式：只允许放**参数**，不允许把生成结果当参数塞回去。 | 输入 |
| **生成品 (generated artifact)** | 由参数模型计算出的几何（layout JSON / SVG / 求解工程）。 | 输出 |
| **回归 (regression)** | 用基线参数生成几何，与基线几何比对，偏差 ≤ 容差。 | 验证 |
| **扫描 (sweep)** | 参数取不同值 → 生成 → 求解 → 结果表。 | 闭环 |

**判定口诀**：能"给参数出新几何"的才叫参数化；只能说"当时长这样"的叫基线。

## 2. 五条不变量（可执行）

| 编号 | 不变量 | 违反表现 |
|---|---|---|
| P-01 | **可生成**：参数文件必须能驱动生成器产出几何，生成器不得读取基线几何 | 生成器里又去打开 EDB |
| P-02 | **可回归**：用基线参数生成的结果与基线几何偏差 ≤ 1e-6 mm（或声明的容差） | 重绘后形状不一致却未报偏差 |
| P-03 | **可扫描**：至少 width、gap 两个自由度可改，并给出阻抗/损耗结果 | 改 width 需要重新提取 |
| P-04 | **单一职责**：提取器只出基线、生成器只吃参数、渲染器只画图 | 一个脚本既提取又生成 |
| P-05 | **来源可溯**：基线文件写 `source`（aedb/brd + 时间），参数文件写 `derived_from`（基线文件路径） | 文件里没有来源字段 |

## 3. 文件命名与元数据约定

| 用途 | 命名 | 必填元数据 |
|---|---|---|
| 基线几何/实测 | `*_baseline*.json`、`*_extracted*.json` | `kind: "baseline"`, `source`, `extracted_at` |
| 参数文件 | `*_param*.json`、`*_params*.json` | `kind: "parametric"`, `derived_from`, `degrees_of_freedom` |
| 生成品 | `*_generated*.json`、`*_layout.json` | `generator`, `from_params` |
| 渲染件 | `*.svg` / `*.png` | 无（但标题里应注明 baseline / parametric） |

禁止：参数文件里出现 `outline`、`points`、`polygon` 这类**几何结果**字段当作参数；
几何结果只能出现在生成品里（基线快照除外，且必须标 `kind: baseline`）。

## 4. 脚本分类（审查用）

| 类别 | 判定信号 | 允许的写入 |
|---|---|---|
| `baseline_extract` | 读 `.aedb`/`.brd`，**没有**生成输入的 width/gap 参数 | 只写基线文件 |
| `parametric_generate` | 接受 width/gap/中心线等参数，**不读** EDB | 只写生成品 |
| `render_only` | 只读 JSON/SVG，只写 SVG/PNG | 渲染件 |
| `solve` | 读生成品/工程，只写结果（s2p/score） | 结果 |
| `mixed`（违规） | 同时读 EDB 且接受 width/gap 且写“参数”文件 | — |

## 5. 当前项目映射（本次审查结果）

| 脚本 | 分类 | 判断依据 |
|---|---|---|
| `tools/layout/extract_lane_parameters.py` | **baseline_extract** | 读 EDB，产出 `outline + width` 快照；参数文件里是几何 → 必须标 `kind: baseline` |
| `tools/layout/render_lane_params_svg.py` | **render_only** | 只读参数/基线文件画图 |
| `tools/layout/rebuild_lane_reference_layout.py` | **baseline_extract**（几何为真实提取） | 读 EDB，重建参考面但走线仍是快照 |
| `tools/layout/generate_board_diff_layout.py` | **parametric_generate** | 由 width/gap/length 生成几何，不读 EDB |
| `tools/layout/generate_diff_via_channel_layout.py` | **parametric_generate** | 由 spec 生成几何 |
| `tools/layout/render_edb_core_pairs_svg.py` 等 | **baseline_extract / render_only** | 读 EDB 出图 |

结论：现有"参数文件"（`lanes_param/*.json`）实质是**基线**，应改名为 `*_baseline.json` 并标 `kind: baseline`；
真正的参数模型（中心线 + width/gap → 生成）尚未实现，是下一步要对齐 P-01/P-03 的工作。

## 6. 审查方式

```powershell
python tools/workflows/audit_param_semantics.py --json projects/dsp_cpwg_baseline/runs/param_semantics.json
```

输出每个脚本的分类、违规项（P-01..P-05），FAIL 时退出码非 0，可挂进 `check_all`。

## 7. 补充（2026-12-13）：第三类 —— 可复现快照

实际工作中还有一类，介于"基线"和"真参数化"之间：

| 类别 | 能力 | 典型产物 |
|---|---|---|
| 基线 baseline | 记录"当时长这样"，只能看 | EDB 提取的原始 JSON |
| **可复现快照 reproducible_snapshot** | 记录**精确轮廓 + 实测宽/间距/长度 + 参考层**，能逐点 1:1 重绘 | `lanes_param/*.json` |
| 真参数化 parametric | 给中心线 + width/gap **生成**新几何，可扫描 | （待实现） |

判定：`lanes_param/*.json` 属于**可复现快照**（kind = reproducible_snapshot），
它满足"1:1 重绘"，但**不是**参数化——改线宽仍需要重新提取。
真参数化的判据仍是 P-01/P-03：能由 width/gap 出新几何并扫阻抗。

命名约定（快照）：文件里必须有 `kind: "reproducible_snapshot"`、`source`、
`reproduce`（重绘方式）与 `widths_mm`（实测线宽集合）。

## 8. 历史文件的祖父级豁免

本规则生效（2026-12-13）之前生成的产物（`diff_cpwg_tlf50` 历次 baseline、
`layout/core_pairs/*_param_layout.json` 等）不追溯改名，审查脚本以
`grandfathered` 形式列出（WARN，不计 FAIL）。

## 9. 三级阶梯：基线化 → 快照化 → 参数化

三个词不是同义词，而是一条能力递增的阶梯；每一级都必须**先满足前一级**。

| 级别 | 名称 | 定义 | 判定证据 | 本项目状态 |
|---|---|---|---|---|
| L0 | **基线化** | 把真实版图钉死成只读快照（几何、网络、层），只求"当时长这样" | 文件带 `kind: baseline` + `source` + `extracted_at` | 完成（EDB 提取、分层 SVG、多层制造图） |
| L1 | **快照化** | 在 L0 之上再保证**逐点 1:1 重绘**：精确轮廓 + 实测宽/间距/长度 + 重建参考层 | `kind: reproducible_snapshot` + `reproduce` + `widths_mm`；参数文件重绘与基线几何偏差 ≤1e-6 mm | 完成（TOP 32 对 / L4_ART 16 对） |
| L2 | **参数化** | 在 L1 之上再保证**可生成、可扫描**：只给中心线 + width/gap 就能生成新几何，并扫阻抗 | `kind: parametric` + `degrees_of_freedom`；width/gap 改变后几何自动重算 | 未做（生成器已有 `generate_board_diff_layout.py`，尚未接入真实中心线） |

**升级条件（硬门槛）**

- **L0 → L1**：能只凭参数文件重绘，且与基线几何偏差为零；参考层按规则重建（TOP→L2，内层→上下两层）。
- **L1 → L2**：几何必须由 `f(centerline, width, gap)` 生成；基线轮廓只用于**回归比对**，不再作为输入；
  同时要能给出 width × gap 的阻抗/损耗表（P-03）。

**一句话**：基线化是"记下来"，快照化是"能一模一样重画"，参数化是"能照参数画出新的"。
