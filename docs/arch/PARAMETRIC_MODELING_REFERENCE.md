# 参数化建模知识参考（PCB / 几何 / CAD 视角）

Status: Active v1.0
Domain: ARCH
Date: 2026-12-13
Related: `docs/arch/PARAM_VS_BASELINE_SEMANTICS.md`、`docs/dsp_sim/LANE_PARAM_MODEL.md`、
`tools/layout/param_model_lane.py`、`tools/layout/compare_param_vs_snapshot.py`

## 0. 为什么写这份

前面几轮在"参数化建模"上反复踩坑（一条全局贝塞尔、buffer 分辨率、单位混用、焊盘混入走线），
根因不是代码能力，而是**缺少对既有概念与工业表示的对照**。本文把相关知识与工业界的标准做法整理成可查的条目，
供实现时对照，不再凭直觉试。

## 1. 三层含义，先分清

| 层 | 含义 | 与本项目对应 |
|---|---|---|
| **参数化 CAD（history/feature-based）** | 几何由"特征配方"（拉伸、孔、倒角、圆角…）生成，改参数即重建；与之相对的是**直接建模** | 我们的"特征"= 直线段 / 圆弧段 / 焊盘 / 参考平面 |
| **几何表示** | 同一形状的多种表达：段+弧、折线+宽度、Bézier/B 样条、多边形 | 参数文件里的 `centerline` + `width` 就是"折线+宽度"表示 |
| **参数化版图** | 版图中尺寸/形状由参数与约束驱动（而非固定图形） | `lanes_parametric/*.json` 的 `degrees_of_freedom` |

参数化建模的核心是"**配方 + 参数 → 几何**"，不是"把几何存下来"。存几何是快照（见语义文档 L1）。

## 2. 工业界的走线表示（可直接对照）

| 格式 | 走线表示 | 宽度/形状 | 备注 |
|---|---|---|---|
| **Gerber（X2/RS-274X）** | `G01` 直线、`G02/G03` 圆弧（需 `G75` 多象限模式）、`D01` 描画 | 由选择的**光圈（aperture/D 码）**决定线宽；圆弧只能用圆形光圈 | 圆弧参数是 I/J 增量而非半径，必须多象限模式 |
| **ODB++** | features 文件里 `L`（Line）/`A`（Arc）记录 | 线宽 = 所用**符号**的宽度 | 圆弧必须用圆形符号绘制 |
| **IPC-2581** | `<PATH>` + `<POLYLINE>`/弧段，`linedesc` 引用线宽 | 线宽在 `linedesc` 定义 | 与 padstack 引用分离（`padstack_ref`） |

**共同点（重要）**：走线 = **中心线（段/弧）+ 线宽**，焊盘 = **独立对象（padstack）**，参考平面 = 独立图形。
这正是我们最终要的结构：**不要把焊盘并进 offset 出来的走线多边形里**。

参考：
- Gerber 规范（G01/G02/G03/G75 圆绘制）：<https://www.ucamco.com/files/downloads/file_en/554/gerber-layer-format-specification-revision-2026-05_en.pdf>
- ODB++ 格式说明（L/A 记录、符号宽度、圆弧用圆形符号）：<https://odbplusplus.com/wp-content/uploads/sites/2/2020/03/ODB_Format_Description_v7.pdf>
- ODB++ 用户手册（features 文件、符号段）：<https://odbplusplus.com/wp-content/uploads/sites/2/2020/03/odb_spec_user.pdf>
- IPC-2581 资料（PATH/POLYLINE、linedesc、padstack_ref）：<https://www.ipc.org/system/files/technical_resource/E7%26S22_01.pdf>

## 3. 曲线表示：选型规则

| 表示 | 插值性 | 优点 | 缺点 | 适用 |
|---|---|---|---|---|
| **折线（polyline）** | 通过所有点 | 精确、可逆、无拟合误差 | 点数多、曲率不连续 | 扫描/提取结果、逐点复核 |
| **圆弧段（arc, G1）** | 通过端点与半径 | 与走线工艺/EDA 表示一致，曲率连续 | 需解角点与半径 | **走线拐角首选** |
| **三次 Bézier（cubic）** | 通过两端点，不通过控制点 | 端点切向可控、易做 G1 拼接 | 曲率在拼接处可能跳变 | 平滑过渡、拐角圆滑化 |
| **B 样条（B-spline）** | **不插值**（逼近） | 形状保持、控制点少 | 端点/拐角被"抹平"，产生系统偏差 | 整体平滑、抗噪 |

**关键教训**：一整段走线**不能**用一条全局 Bézier/B 样条拟合。真实走线是"直线段 + 拐角圆弧 + 直线段"，
全局曲线会在每个拐角处把尖角抹成缓弯，产生 0.03–0.12 mm 级的系统偏差（与我们实测 p50 34–62 µm 吻合）。

正确做法（工业界一致）：**逐段建模**——直线段用直线（零误差）、拐角用圆弧（R 由两直线夹角与工艺定）或短 Bézier 过渡，
拼接处保证 **G1（切向连续）**即可；G2 只在有明确工艺要求时才做。

参考（Bézier vs B 样条插值性与形状保持）：<https://core.ac.uk/download/573857408.pdf>

## 4. 从中心线生成铜箔：offset / buffer

- 数学定义：`buffer(d)` = 几何与半径 |d| 圆的 **Minkowski 和**（负值为差）。
  shapely 文档：<https://shapely.readthedocs.io/en/stable/reference/shapely.buffer.html>
- 参数含义（shapely 2.x）：`cap_style`（round / flat / square）、`join_style`（round / mitre / bevel）、`mitre_limit`、`quad_segs`。
- **弦高误差**：round join 用 `quad_segs=n` 时每 1/4 圆分 n 段，弦高 ≈ `r·(1 − cos(π/(2n)))`。
  例：r=0.125 mm、n=8 → ≈ 2.4 µm；n=16 → ≈ 0.6 µm。**要 10 µm 判据，n≥8 就够**（我们之前用 10，误差不是来源）。
- 常见坑：
  1. 重复顶点/`inf` 顶点会让 buffer 返回空或爆炸（我们在 EDB `center_line` 上真实遇到过）；
  2. 单位混用（m vs mm）会让 buffer 半径差 1000 倍，表现为"轮廓完全不对"；
  3. `mitre_limit` 太小会把尖角截断，看起来像被"削平"。

## 5. 参数化 CAD 的概念对照

- **特征（feature）**：一段直线、一个圆弧、一个焊盘、一个参考面，都是特征；特征是参数化重建的最小单元。
- **参数 vs 约束**：参数是自由度（width/gap/length/R），约束是几何关系（G1 连续、等长、间距）。
- **重建（rebuild）**：改参数 → 重算特征 → 重新求交/拼接 → 输出几何；不允许手工补面。
- 参考（parametric/associative、feature-based、direct modeling 的定义与差异）：
  <https://patents.google.com/patent/US20120109591A1/en>

## 6. 1:1 复现的误差预算（把"大误差"拆成可攻项）

| 来源 | 量级 | 处理 |
|---|---|---|
| 走线端点被焊盘覆盖 | 0.02–0.03 mm | **焊盘独立建模**；走线端按焊盘裁切，回归排除焊盘区 |
| 拐角用全局曲线平滑 | 0.03–0.12 mm | **分段**（直线+圆弧/贝塞尔） |
| 扫描切片粗（0.1 mm） | 0.01–0.05 mm | 细化到 0.02–0.05 mm；宽度用**逐片**值 |
| buffer 弦高 | 0.6–2.4 µm | `quad_segs ≥ 8` |
| 单位/脏点（inf、重复点） | 1–22 mm（爆炸） | 快照期校验：非有限顶点剔除、bbox 自洽校验 |
| 光栅化量化（骨架法） | ≈ 半个网格（0.01 mm） | 只在骨架法下存在；扫描拟合无此项 |

## 7. 与本项目当前实现的映射

| 环节 | 现在 | 应该 |
|---|---|---|
| 快照 | `lanes_param/*.json`：中心线 + 实测宽 | 保持（L1 快照） |
| 中心线来源 | EDB `center_line`（有脏点/错位）→ 扫描拟合（切片质心 + B 样条，全覆盖） | **扫描拟合保留**，但把整段曲线换成**分段特征** |
| 铜箔生成 | `LineString.buffer(w/2, round, round, quad_segs=10)` | 保留（方法正确） |
| 焊盘 | 目前混在走线里（残差主因） | **独立 padstack 对象** |
| 对比判据 | p99 ≤ 10 µm、max ≤ 20 µm（焊盘区除外） | 保留，并挂门禁 |

## 8. 推荐实现顺序（下一步）

1. **角落检测**：扫描点流折线化（角度阈值 10–15°），切成 `line` 与 `corner` 两类特征；
2. **直线拟合**：两点定线（零误差）；
3. **拐角拟合**：由两直线切向求交得拐点，按工艺半径 R 建圆弧（R 可选：min(宽/2, 工艺最小)）；
4. **拼接与 offset**：G1 拼接成复合路径 → `buffer(w/2, round, round)`；
5. **逐片宽度**：切片 0.05 mm，宽度取逐片值的中位数与分布，而不是全局一个数；
6. **焊盘独立**：从 padstack 取形状，单独建模；回归时排除焊盘 bbox；
7. **回归**：重跑 `compare_param_vs_snapshot.py`，目标 `p99 ≤ 10 µm、max ≤ 20 µm`。

## 9. 术语表

| 术语 | 含义 |
|---|---|
| G0 / G1 / G2 | 位置 / 切向 / 曲率连续 |
| Minkowski 和 | 几何与圆的"膨胀"，即 buffer |
| padstack | 焊盘栈（含过孔、内层焊盘、反焊盘） |
| D 码 / aperture | Gerber 里决定线宽与焊盘形状的光圈 |
| feature-based | 由特征列表驱动几何重建的建模方式 |
| 弦高（chord height） | 圆弧离散成折线时弓高误差 |
