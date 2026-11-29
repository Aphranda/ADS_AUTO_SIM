# VIA 任务进度

Status: Active
Domain: VIA
Canonical: `docs/via/VIA_TASK_PROGRESS.md`
Related: `docs/via/VIA_TODO.md`, `docs/via/VIA_ARCHITECTURE.md`
Last updated: 2026-11-29

## 文档接口

- 只追加，不覆盖；失败条目保留原始错误与回退结果。
- 最新在顶部，写在"当前 checkpoint"之后。
- 每条对应 `VIA_TODO.md` 的任务 ID，并给出可复跑的路径。

## 当前 checkpoint

VIA-20261129-001 之后：几何与端口链路已固化，端口正确性未通过（T06 BLOCKED），
下一步是 T07 收敛重跑。工作树在 `main` 分支，提交 `321b692`（几何/脚本）。

## 记录

### VIA-20261129-002：按治理标准重整文档与目录

- **任务**：无（仓库治理）
- **变更/提交**：新建 `docs/`（总索引、契约登记、VIA 域三件套、分析与手册）；
  受治文档全部加 5 字段元数据；新增文档门禁 `tools/docs/check_docs_gate.py`
- **构建/验证**：`python tools/docs/check_docs_gate.py`
- **结果**：PASS
- **证据**：门禁输出；`docs/README.md`、`docs/DOCS_REGISTRY.md`
- **失败/回退**：无
- **下一步**：T07 收敛重跑

### VIA-20261129-001：整理项目并提交（不含 PPT）

- **任务**：无（仓库治理）
- **变更/提交**：提交 `321b692`。归档 11 个一次性脚本到 `archive/diff_via_sim_2026-11/tools/`；
  删除可再生成的中间版本（`pcb/v2..v20`）、旧 3D Modeler 求解残留（469 MB）；
  `.gitignore` 增加 AEDT 求解产物、PPT、可再生成结果规则
- **构建/验证**：`git show --stat`；目录大小 493 MB → 16 MB
- **结果**：PASS
- **证据**：提交 `321b692`
- **失败/回退**：首次 `git add` 时 `.pyaedt` 被当作文件删除失败，实为目录，改由 `.gitignore` 忽略
- **下一步**：文档治理

### VIA-20261126-005：端口建立与审查（不通过）

- **任务**：VIA-T05 / VIA-T06
- **变更/提交**：`tools/hfss/create_gcpw_ports_edges.py`
- **构建/验证**：`Setup_0to38G`，2 次自适应，ΔS 0.08，401 点；求解 1017.9 s
- **结果**：**FAIL**（端口链路通，S 参数开路）
- **证据**：`projects/Diff_Via_Sim/pcb/cmp_B/ports_edges.json`、`ports_edges.s4p`
  - S11 = −0.3 dB / S31 = −70.6 dB @5 GHz；S11 = −0.1 dB / S31 = −118.7 dB @19 GHz
- **失败/回退**：EDB 侧建端口两次（`create_gcpw_ports_edb.py`、`create_gcpw_ports_repo_flow.py`）
  存盘成功但重开工程后 `port_list` 为空——`.aedt` 会覆盖 `.aedb`；
  回退到 AEDT 侧按已知边号建端口（edge 5 = 起点端面，edge 2 = 终点端面）
- **下一步**：T07 收敛重跑，再判是否 T08

### VIA-20261126-004：A/B 挖空方案对比

- **任务**：VIA-T03 / VIA-T11
- **变更/提交**：`build_diff_via_pcb.py --relief {cpw,uniform}`、`compare_relief_variants.py`
- **构建/验证**：两版各 83 图元、40 项审计全过
- **结果**：PASS
- **证据**：`pcb/cmp_A/`、`pcb/cmp_B/`、`pcb/cmp_AB.png`
- **失败/回退**：对比图首版中文变方框（Pillow 用西文字体），改用 `msyh.ttc`
- **下一步**：同一组端口下比 TDR（T11）

### VIA-20261126-003：L1/L6 挖空与地孔修正

- **任务**：VIA-T03 / VIA-T04
- **变更/提交**：挖空改圆角长圆、无走线区补铜、缝合孔避让过孔、回流孔贴近反焊盘
- **构建/验证**：`audit_diff_via_pcb_layout.py` 40 项
- **结果**：PASS
- **证据**：`pcb/cmp_B/audit.json`（J3 间距 2.000 mm、K1 孔间距 0.300 mm、I3 净距 0.200 mm）
- **失败/回退**：整改过程中曾出现缝合孔与信号孔焊盘净距 0.014 mm（J 项判 FAIL），
  改为过孔附近缝合孔沿 y 向外鼓出到 ±1.45 mm
- **下一步**：端口

### VIA-20261126-002：由 3D Modeler 切换到 3D Layout

- **任务**：VIA-T01
- **变更/提交**：`build_diff_via_pcb.py`（3D Layout 版）、`audit_diff_via_pcb_layout.py`
- **构建/验证**：83 图元，`ValidateFullDesign = True`，40 项审计
- **结果**：PASS
- **证据**：`pcb/cmp_B/build.json`、`audit.json`
- **失败/回退**：3D Modeler 版的端口/波导结果不可用（波端口相交、平面短路），
  保留为几何对照：`projects/Diff_Via_Sim/model/`，文档归档到 `docs/legacy/via/`
- **下一步**：几何口径修正

### VIA-20261126-001：M9 六层参数化建模（3D Modeler）

- **任务**：VIA-T01
- **变更/提交**：`build_diff_via_channel.py`、`audit_diff_via_channel.py`、层叠 `M9_6L_1P6MM.json`
- **构建/验证**：实体回读 + 30 项解析审计
- **结果**：PARTIAL（几何成立，端口不通）
- **证据**：`projects/Diff_Via_Sim/model/diff_via_channel_audit.json`
- **失败/回退**：波端口与平面相交、电路端口无参考导致 S11≈0 dB
- **下一步**：换 3D Layout（见 002）

## 验证与证据索引

| 证据 | 路径 |
|---|---|
| 几何审计（40 项） | `projects/Diff_Via_Sim/pcb/cmp_{A,B}/audit.json` |
| 建模报告 | `projects/Diff_Via_Sim/pcb/cmp_{A,B}/build.json` |
| 版图数据 | `projects/Diff_Via_Sim/pcb/cmp_{A,B}/layout_{a,b}.json` |
| 端口结果 | `projects/Diff_Via_Sim/pcb/cmp_B/ports_edges.json` |
| S 参数 | `projects/Diff_Via_Sim/pcb/cmp_B/ports_edges.s4p` |
| 门禁 | `python tools/docs/check_docs_gate.py` |

## 失败与回退

保留在上面的条目里，不单独摘要。重点两条：
EDB 端口被 `.aedt` 覆盖（002/005）、`ValidateFullDesign` 不校验端口（002）。

## 下一 gate

T07：6 次自适应 / ΔS 0.02 / 101 点重跑，判据 `S11 < −10 dB` 且 `S21 > −4 dB @19 GHz`。
