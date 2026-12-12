# 开源资料查证台账（先查资料，不许猜）

> **核心约束（本轮起强制执行）**：碰到 API 不会用、报错看不懂、行为不符合预期时，
> **先查官方文档 / 开源仓库源码 / 示例**，再动手；查到的结论连同出处（URL 或
> `<repo>\\.deps\\...:行号`）记进本文件。禁止"试一下看看"式猜测，更禁止把猜出来的
> 结论写进交接单或报告。
>
> 为什么立这条规矩：本项目已经为"猜"付过两次代价——
> ① 以为 `setup["Frequency"]` 就是自适应频率，实际自适应频率在 `AdaptiveSettings`（白跑两轮）；
> ② 以为"端口删不掉"，实际开放源码里 `LayoutObj.delete()` 一直是公开 API，只是 pyedb 的
> wrapper 没暴露（多绕了两轮，还差点让人去点 GUI）。

## 1. 环境里的"资料"就在手上

`<repo>\.deps` 里装的就是这些开源包本身，**源码 + docstring 就是第一手资料**，
查它们和查网页等价，而且不会因为网络不通而查不到：

| 包 | 本地路径 | 说明 |
|---|---|---|
| pyedb 0.88 | `<repo>\.deps\pyedb\` | EDB 的高层封装（gRPC 后端），`Edb.ports`、`excitation_manager.*` |
| ansys-edb-core | `<repo>\.deps\ansys\edb\core\` | EDB 的底层对象模型，**gRPC 原语都在这层** |
| pyaedt 1.10 | `<repo>\.deps\ansys\aedt\core\` | AEDT 控制层（`Hfss3dLayout`） |
| scikit-rf 2.3 | `<repo>\.deps\skrf\` | 混合模/TDR |

## 2. 已查证条目

### 2.1 删除端口 / 终端（此前误判为"没有 API"）

| 项 | 结论 |
|---|---|
| 正确做法 | `edb.ports[name].core.delete()` —— pyedb 的 wrapper 对象把底层对象挂在 `.core`，底层 `LayoutObj.delete()` 发 gRPC `Delete` |
| 源码依据 | `<repo>\.deps\ansys\edb\core\inner\layout_obj.py:37`：`def delete(self)` → `self.__stub.Delete(...)` |
| 文档依据 | [EdgeTerminal.delete（PyAnsys EDB core API）](https://edb.core.docs.pyansys.com/version/dev/api/_autosummary/ansys.edb.core.terminal.EdgeTerminal.delete.html) —— "Delete the layout object." |
| 继承关系 | `<repo>\.deps\ansys\edb\core\terminal\edge_terminal.py:133` `class EdgeTerminal(Terminal)` → `Terminal` → `ConnObj` → `LayoutObj`，所以 `delete()` 直接可用 |
| 实测 | 在 `cutout/TX1.aedb` 的副本上删掉 2 个端口，`edb.save()` 后重开：`ports = []`（`.simads/try_core_delete.py`） |

### 2.2 建"竖直边缘端口"（vertical edge port）

| 项 | 结论 |
|---|---|
| 正确做法 | `edb.excitation_manager.create_edge_port_vertical(prim_id, point_on_edge, port_name=..., impedance=50, reference_layer="<地平面层>")` |
| 源码依据 | `<repo>\.deps\pyedb\grpc\database\source_excitations.py:2366` 定义；`:2386` 明确 "The point must be on the target edge but not on the two ends of the edge." |
| 文档依据 | [SourceExcitation（pyedb docs，含 `create_edge_port_vertical` 示例）](https://edb.docs.pyansys.com/version/0.84/autoapi/pyedb/grpc/database/source_excitations/SourceExcitation.html) |
| 参数语义 | `reference_layer` 是**参考地平面所在层**（该层必须有铜），不是"任意层名"；`hfss_type` 默认 `Gap` |
| 实测 | `cutout/TX1_4p.aedb`：近端 2 个端口从 TOP 焊盘底边中点打到 `L2_GND`，远端 2 个端口从 L4_ART 走线顶边中点打到 `L3_GND`；AEDT `ValidateCircuit=1` |

#### 2.2.1 参考面是"最近的金属"，不是"传入的层名"

官方手册明确：*"The Reference surface automatically defaults to the closest signal layer
(with geometry) ... above or below the primary terminal"* ——
参考面由 HFSS 取离端口最近的**有铜**层，`reference_layer` 只是给竖直端口的"竖直约束"目标。
来源：[HFSS 3D Layout 手册 v261（PDF，Assigned Reference / Layer Alignment 段）](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/PDFs/HFSS%203D%20Layout.pdf)，
另见 [Module 4: HFSS 3D Layout Ports](https://innovationspace.ansys.com/courses/wp-content/uploads/sites/5/2021/07/HFSS_3DLGS_2019R3_EN_LE04_Ports-1.pdf)（"Gap Ports Find the Closest Reference Plane"）。

#### 2.2.2 `reference_layer` 回读会"低一层"（已定位，待 s4p 复核）

实测（`TX1_4p.aedb`）：传入 `L2_GND` → 回读 `L3_GND`；传入 `L3_GND` → 回读 `L5_GND`。
源码对比给出解释：pyaedt 旧实现 `create_edge_port_vertical` 传的是 **Layer 对象**
（`reference_layer = self._pedb.stackup.signal_layers[reference_layer]`，
见 [pyaedt edb_core/hfss 源码](https://raw.githubusercontent.com/ansys/PyAEDT-docs/master/_modules/pyaedt/edb_core/hfss.html#EdbHfss)），
而 pyedb 0.88 gRPC 实现（`.deps/pyedb/grpc/database/source_excitations.py:2420-2424`）直接
`pos_edge_term.reference_layer = reference_layer` 传**字符串**。字符串被当成 layer id 解释就会偏移。
判据：若 4 端口 s4p 的 SDD11/SDD21 合理（不是全反射），说明 HFSS 已按"最近金属"解析，回读偏移只是显示/存储问题；
若结果异常，则改为传 Layer 对象（`edb.stackup.signal_layers["L2_GND"]`）重建端口。

### 2.3 其他已查证

### 2.4 端口序 / 混合模配对（本轮踩过的坑，有文献）

| 项 | 结论 | 出处 |
|---|---|---|
| 插入损耗可能是 S31 | "In this labeling scheme, the insertion loss of the first line is actually the S31 matrix element, and the near-end crosstalk is S21." | [Teledyne LeCroy: Avoid a common S-parameter problem](https://de.teledynelecroy.com/doc/avoid-a-common-sparameter-problem) |
| 低频谱大小反推端口序 | "If S31 looks like an insertion loss and has a nearly 0 dB value at low frequency, then the port assignments were labeled as in case B." | [BitifEye/信号完整性白皮书](https://www.signalintegrityjournal.com/ext/resources/White-papers-App-notes/2024/December2024/BitifEye_WP2_TR12_ApproachingPerfectReceiverToleranceTests_Pathak_v2.pdf) |
| 混合模默认配对 | `s2sdd` 默认 1,2 = 正端、3,4 = 负端；若实际是 1,3 与 2,4，必须先重排 | [MathWorks 问答](https://kr.mathworks.com/matlabcentral/answers/1894865-how-can-i-plot-s-parameter-of-differential-signal-sdd21-on-matlab) |
| 低频串扰本来就大 | "即使在低频段，相邻两传输线之间的串扰大小也和被干扰传输线是哪个端口有关…S31 不等于 S41"；数值大说明耦合很紧 | [利用 S 参数描述串扰（EEPW）](https://www.eepw.com.cn/article/259760.htm) |

**规则（写进流程）**：读任何 sNp 之前，先读文件头 `! Port[n] = ...` 并写下配对；
配对不确定时，用"低频 |S_trans| ≈ 1 的那一对就是直通"来反推，再算混合模。

| 主题 | 结论 | 出处 |
|---|---|---|
| 3D Layout 自适应频率位置 | `properties/AdaptiveSettings/SingleFrequencyDataList/AdaptiveFrequencyData/AdaptiveFrequency`（默认 5 GHz），`Frequency` 只是扫描范围 | 工程 `.aedt` 的 `SolveSetup` 段 + `pyedb` 读回的 `setup.props` |
| Touchstone 扩展名 | 必须与端口数一致（2 端口 `.s2p`），否则 scikit-rf 按 4 端口解析 | 实测报错 `operands could not be broadcast (1,9)/(1,8)` |

## 3. 查证流程（每次照做）

1. 先在 `<repo>\.deps` 里 `grep` 目标 API 的 `def`/docstring（`Select-String`）。
2. 再看官方文档（pyedb / ansys-edb-core / pyaedt），优先 API reference 页。
3. 两边都找不到，才做**最小可复现实验**，并把结果当"实测"而不是"文档"记录。
4. 把结论 + 出处写进本文件 §2，再改代码/文档；报告里引用条目号。

## 4. 网络说明

本机访问 `raw.githubusercontent.com` 与 `edb.docs.pyansys.com` 时常超时；
`web_search` 可用。因此**优先查本地 `.deps` 源码**，网页只作为二次确认，
出处仍然记录，便于以后复查。
