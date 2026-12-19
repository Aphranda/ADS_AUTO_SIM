# 参数化建模 待办清单（TODO）

> **执行顺序已更新**。以 [Allegro 原生建模迁移决策](../../../docs/WORKFLOWS.md) 为准。先完成单对差分线原生读取、零改动重建和局部误差验证，再扩展至过孔及平面。下文 D2、D3 的 PASS 仅表示旧指标通过。P0 的平滑、短桩剔除、简化平面选项仅用于历史或简化模型，不阻塞原生基准。P1 的 EDB 提取器留作交叉检查，背钻按原板实值读取，不默认全部去除。

Status: Active v1
Domain: DSP_SIM
Date: 2026-12-14
约定：`P0` = 需要你决策后才能继续；`P1` = 我可直接开工；`P2` = 依赖 P1。

## 一、已完成（可复现、有门禁）

| # | 事项 | 证据 |
|---|---|---|
| D1 | 信号线 1:1 参数化（中心线 + 拟合宽度 + 参考层，参数里无几何） | `dsp_{top,l4_art}_lanes_parametric.json` |
| D2 | 收敛判据（profile 度量）：TOP p99 3.37 / max 3.37 µm；L4 p99 2.48 / max 2.74 µm（**均 PASS**） | `runs/param_vs_snapshot_{top,l4_art}_profile.json` |
| D3 | 平滑版（按 net 合并 + Hermite 桥接）：TOP p99 3.37；L4 p99 **1.28** / max 1.29 µm | `runs/param_vs_snapshot_*_smooth.json` |
| D4 | 参考层由参数生成：TOP→L2_GND；L4_ART→L3_GND+L5_GND（bbox+1.5 mm） | `dsp_*_with_refs_layout.json`、`reference_review.svg` |
| D5 | Allegro 风格转角：剔除锯齿/小振幅折点 + 圆角/螺线平滑（`--corner-style allegro`） | `board_diff_pairs_*_allegro.svg` |
| D6 | 三种平滑算法：`fillet` / `clothoid`（默认）/ `chaikin` | `param_model_lane.py --smooth-algo` |
| D7 | 焊盘过渡短桩剔除（<0.3 mm 不出图，与回归口径一致） | `--min-length-mm` |
| D8 | 门禁：PM-14a（p50>10 µm → FAIL，硬）、PM-14b（max>20 µm → WARN）、度量自检 `w18` | `check_all --no-smoke` 6 关全绿 |
| D9 | 旧产物归档（24 项，含清单） | `archive/MANIFEST.json` |

## 二、P0 待你决策

| # | 问题 | 选项 | 影响 |
|---|---|---|---|
| P0-1 | 转角平滑口径定稿？ | A. clothoid + R=0.5 mm（当前）／B. biarc 严格 G2／C. 回退 fillet(w/2) | 决定出图与后续模型口径 |
| P0-2 | 0.14 mm 焊盘过渡短桩是否入模？ | A. 归入 padstack（与焊盘一体）／B. 永久剔除 | 影响"1:1"完整性 |
| P0-3 | 平滑版是否替换现有基准？ | A. 替换（`_smooth` 转正）／B. 两套并存，标注用途 | 影响后续仿真用哪份参数 |
| P0-4 | 参考平面范围口径 | A. 铜箔 bbox+1.5 mm（当前）／B. 按板框／C. 每层实际铺铜 | 影响平面开窗与仿真 |

## 三、P1 可直接开工

| # | 事项 | 验收标准 |
|---|---|---|
| P1-1 | **修过孔提取器**（`extract_vias_parametric.py` 当前返回 0，异常被吞） | 能导出全板 7032 个 padstack 实例；每个含 net/x/y/padstack/层跨/backdrill_* |
| P1-2 | **过孔 1:1 参数化**（钻孔、盘、层跨、背钻字段） | `vias_parametric.json` 数量与 EDB 一致；抽样坐标误差 = 0 |
| P1-3 | **生成器 `--with-vias`**：按参数画 pad+drill+背钻轮廓 | 出图与板上位置逐点吻合；1:1 回归 PASS |
| P1-4 | 背钻策略落地：默认所有信号过孔背钻，`stub_removed_mm` 全去 | 与 EDB `backdrill_*` 逐项比对一致 |

## 四、P2 依赖 P1

| # | 事项 | 说明 |
|---|---|---|
| P2-1 | padstack 建模（焊盘 + 颈缩作为一体 feature） | 解决 P0-2 的短桩问题 |
| P2-2 | 参考平面**开窗/避让** | 去过孔、去焊盘、去颈缩 |
| P2-3 | 背钻几何（stub 区域显示为无铜） | 依赖 P1-4 |
| P2-4 | 约束文档补 PM-15（背钻默认）/ PM-16（Allegro 转角规则） | 目前代码有、文档缺 |
| P2-5 | README / MANIFEST 更新（smooth vs plain、allegro 口径） | 基准目录说明 |

## 五、P3 仿真与验证

| # | 事项 | 状态 |
|---|---|---|
| P3-1 | 参数化模型导入 HFSS 3D Layout（端口/叠层） | 未做（此前导入链路已通，AEDT 2026 R1 崩溃未解决） |
| P3-2 | 与快照模型做 S 参数对比 | 未做 |
| P3-3 | 判定参数化模型是否可替代快照模型作为仿真基准 | 未做 |

## 六、已知限制（记录，避免误解）

1. **"折线感"部分来自真实几何**：Allegro 存 line+arc，直段就是直线；密集双折角间距 <2R 时任何圆角都会被钳制。
2. **max 指标受"邻网铜并入 + 焊盘区"影响**：已用 profile 度量（band = 1.0×w/2）解决，口径写在 README。
3. **`rails`、`base_to_gen` 两种度量实现失真**，保留为实验开关，不参与判据。
4. 过孔提取器首版无效（返回 0），属 P1-1。
