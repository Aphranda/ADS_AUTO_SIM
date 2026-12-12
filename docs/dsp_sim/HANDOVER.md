# 交接单：DSP golden 模型低频求解（2026-12-12 晚，第二轮实测更新）

## 0. 一句话状态

**求解链路是通的，模型端口是坏的。**

- `TX1.aedb`（8 层裁切）1 GHz 自适应 **22 分 39 秒解完**，导出 `results/golden_TX1.s2p`（788 B，2 端口）；
  之前记的"求解停滞"是误判（那两次分别死在导出崩和启动挂起）。
- **但这 2 个端口本身不合格**：`P_plus` 落在走线**中段**（t=0.794，距端头 4.8 mm），不是端口面。
  `ValidateCircuit=1` 只查连通性，查不出这个；求解器也照样给结果，于是 S11≈1（50 Ω 负载挂在半路），
  这个 s2p **不是通道测量**。
- 要出 SDD21/Zdiff 需要 4 个"在端面"的端口；而**已建端口删不掉**（pyedb 0.88 gRPC 与 pyaedt/AEDT
  都没有删端口 API，已在副本上逐个试过），所以只能在**无端口的母版**上重建。

## 1. 环境（务必先确认，否则一切白搭）

| 项 | 状态 / 做法 |
|---|---|
| 仓库 | **`D:\Work\ADS_AUTO_SIM`**（不要用 E 盘旧路径 `E:\14.OVLWork\OVLINK_REVIEW`） |
| 源板卡 | `D:\Work\DSP\Data\800G_87803_1291434\800G_87803_1291434-24.1.aedb` |
| Python | `D:\Aphranda\Python\python.exe`；`$env:PYTHONPATH="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"` |
| AEDT | `$env:ANSYSEM_ROOT261="D:\Hardware\ANSYS\ANSYS Inc\v261\AnsysEM"`（2026.1） |
| 许可 | **1055@localhost**，`lmgrd`+`ansyslmd` 常驻；hostid 绑 **WLAN MAC `B0-DC-EF-B8-9F-66`**（旧单写的 `...9F6E` 是错的） |
| 已知坑 1 | pyaedt 1.10：设计里**没有变量**时导出抛 `'nonetype' ... _get_var_list_from_aedt`；先 `app["dummy_len"]="1mm"` |
| 已知坑 2 | 3D Layout 的**自适应频率**在 `AdaptiveSettings/.../AdaptiveFrequencyData`，默认 `5GHz`；只设 `setup.props["Frequency"]` 只改扫描范围 |
| 已知坑 3 | Touchstone 扩展名必须与端口数一致（2 端口写 `.s2p`），否则 scikit-rf 按 4 端口解析报 shape 错 |
| 已知坑 4 | **删端口没有 API**：pyedb `EdgeTerminal` 无 `delete`，`Modeler/Layout` 无 `delete`；pyaedt/AEDT gRPC 无 `DeleteExcitations/Delete/DeleteObjects`。端口只能"建在干净母版上" |
| 已知坑 5 | `TX1_port/TX1_gui/TX1_ports2` 这 4 端口模型**没有地铜**（只有 4 个信号图元），`ValidateCircuit=0`，`failed to collect the port geometry`——不能当参照 |

## 2. 本轮实测证据（都是跑出来的，不是推断）

| 项 | 结果 | 证据 |
|---|---|---|
| `TX1.aedb` 1 GHz 求解 | PASS：`ValidateCircuit=1`、**1359.2 s**、`aedt_errors=[]` | `runs/solve_TX1_full.json` |
| 导出 Touchstone | PASS：788 B，2 端口 | `results/golden_TX1.s2p` |
| **端口位置检查** | **FAIL**：`P_plus` MID_TRACE **t=0.794**；`P_minus` t=0.000 | `results/portcheck_TX1.json` |
| `TX1_port.aedb`（4 端口参数化）求解 | FAIL：`ValidateCircuit=0`，4 个端口全部 `failed to collect port geometry` | `runs/solve_TX1_port.json` |
| 模型盘点（56 个 EDB） | 只有 `cutout/TX1` 与 `solve/TX1` 有地铜但仅 2 端口；`PP_*`/`BL_*` 是 4 端口但为 component/wave 端口，结构不同 | `results/portcheck_TX1_port.json` |
| 2L 消融（上一轮） | `TX1_2L.aedb` 删层 → 端口几何失效（`ValidateCircuit=0`）；删 462 过孔不改变错误 | `runs/solve_TX1_2L_r5.json`、`runs/ablate_novias.json` |

## 3. 下一步（按顺序做）

1. **先试最省的一条**：用 AEDT GUI 打开 `cutout/TX1.aedb`，手动删掉 `P_plus`/`P_minus`
   再存成 `TX1_portfree.aedb`（GUI 能删，API 不能）。这一步只需一次人工操作，之后所有脚本都能接手。
2. **备选：重新裁切**（没有无端口母版时）：源板卡 EDB → AEDT 自带 cutout → 得无端口 body；
   pyedb 没有 cutout API，只能走 AEDT 的裁切功能。
3. **JSON 重铺这条已试过，卡住**：`layout/cutout_TX1_both_layout.json` 的 1:1 多边形点数过大
   （4438/5425 点）且 net 被映射成 `SIG`，`CreatePolygon` 直接报错（见 R78）。
4. **在母版上建 4 个端面端口**（近端一对、远端一对），用
   `edb.excitation_manager.create_edge_port_vertical(prim_id, point_on_edge, reference_layer="L3_GND")`
   （要求点在边上、不在两端），近端取 TOP 焊盘外缘、远端取 L4_ART 走线切面。
5. **先过端口门禁再求解**：`tools/hfss/check_port_placement.py` 必须 PASS（否则 20 分钟的求解白跑）；
   同一门禁也用来复查 `TX1_2L.aedb` 减层后的端口。
6. `ValidateCircuit=1` → 1 GHz 求解 → `score_diff_cpwg_skrf.py` → Zdiff 对 95 Ω。

## 4. 关键文件索引

| 用途 | 路径 |
|---|---|
| 通用求解+导出（带 AEDT `-Logfile` 抓错误） | `runs_solve_cutout.py` |
| 已解工程只补导出（不重解） | `runs_export_only.py` |
| 只读复核 EDB（层/图元/过孔/端口） | `runs_inspect_2l.py` |
| 消融副本（删过孔/GND） | `runs_ablate_2l.py` |
| **端口位置门禁** | `tools/hfss/check_port_placement.py` |
| 减层（只减铜、留介质） | `tools/layout/reduce_layers.py` |
| 端口生成（EDB，旧配方） | `tools/workflows/edb_ports_make.py` |
| 重新铺几何（JSON → 工程） | `tools/hfss/replace_hfss3dlayout_layout_primitives.py` |
| 打分（需 4 端口） | `tools/score_diff_cpwg_skrf.py` |

## 5. 新会话第一件事

```powershell
cd D:\Work\ADS_AUTO_SIM
$env:PYTHONPATH="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"
$env:ANSYSEM_ROOT261="D:\Hardware\ANSYS\ANSYS Inc\v261\AnsysEM"
# 0) 任何求解之前：先确认端口在端面（PASS 才允许花 20 分钟求解）
& D:\Aphranda\Python\python.exe -u tools\hfss\check_port_placement.py `
    projects\dsp_cpwg_baseline\golden\run\cutout\TX1.aedb `
    --out projects\dsp_cpwg_baseline\runs\portcheck_TX1.json
# 1) 链路自检（只导出，不重解，约 30 s）
& D:\Aphranda\Python\python.exe -u runs_export_only.py `
    projects\dsp_cpwg_baseline\golden\run\cutout\TX1.aedb LOW SwLOW `
    projects\dsp_cpwg_baseline\results\golden_TX1.s2p
```

## 6. 残余编号（与 ROUND 报告一致）

| ID | 内容 | 状态 | 复验判据 |
|---|---|---|---|
| R72 | 会话/许可卡死 | 关闭 | `runs/smoke.json` verdict=PASS |
| R73 | "cutout 求解停滞" | 关闭（误判） | `runs/solve_TX1_full.json` analyze=true |
| R70 | 整层导出缺过孔 | 关闭（354 是 layout JSON 口径，EDB 实测 462） | `runs/inspect_TX1_2L.json` vias=462 |
| R71 | 裁切模型出 sNp | **重开**：文件有了（788 B），但端口不合格，**不是通道测量** | 端口门禁 PASS + 4 端口 s4p |
| R74 | 3 层精简模型端口失效 | OPEN（先减层后建端口） | 2L 模型 `ValidateCircuit=1` 且出 s4p |
| R75 | 裁切模型端口不合格：`P_plus` 在走线中段 t=0.79，且缺远端一对 | **OPEN（首要）** | 端口门禁 PASS + 4 端口 |
| R76 | 已建端口删不掉（pyedb/pyaedt 均无 API） | OPEN（只能重建无端口母版） | 母版 `.aedb` 端口数=0 且可建 4 端口 |
| R77 | 端口位置无门禁（`ValidateCircuit` 查不出中段端口） | **关闭**（新增 `check_port_placement.py`） | TX1 判 FAIL、端面端口模型判 PASS |
| R78 | 从 layout JSON 重铺工程失败（`CreatePolygon`，GND 多边形 4438/5425 点、net 映射成 `SIG`） | OPEN（重建改走 GUI 删端口或 AEDT cutout） | 新工程端口数=0 且 `ValidateCircuit=1` |

> 交接原则：**每一轮以证据（ValidateCircuit 输出 / s4p / Zdiff）收口**，不把 `analyze=True` 当成功。
> 新增一条：**先过端口门禁再求解**——一个中段端口能让 22 分钟求解和 788 B s4p 全部变成废数据。
> 停滞判据：`ansysedt` CPU 长期 < 10 s **且** `hf3d.exe` 不在/不增长、无 sNp；
> 真正干活的是 `ENSCOMENGINE.exe` 拉起的 `hf3d.exe`，只看 `ansysedt` 会误判。
