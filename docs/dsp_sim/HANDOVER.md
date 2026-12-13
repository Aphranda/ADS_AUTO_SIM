# 交接单：DSP golden 模型低频求解（2026-12-12 晚，第三轮：4 端口模型已建成）

Status: Active
Domain: DSP_SIM
Canonical: `docs/dsp_sim/HANDOVER.md`
Related: `docs/dsp_sim/PARAM_MODELING.md`、`docs/dsp_sim/PARAM_ATTEMPT_LOG.md`、`docs/dsp_sim/LOG_CONVENTIONS.md`、`docs/dsp_sim/EVIDENCE_INDEX.md`
Last updated: 2026-12-13
Owner: DSP_SIM

## 0. 一句话状态

**求解链路通，端口结构这一关也过了：`cutout/TX1_4p.aedb` 已建成 4 个端面端口，`ValidateCircuit=1`。**

- `TX1.aedb`（8 层裁切）1 GHz 自适应 **22 分 39 秒解完**，导出 `results/golden_TX1.s2p`（788 B，2 端口）；
  之前记的"求解停滞"是误判（那两次分别死在导出崩和启动挂起）。
- 但原模型那 2 个端口**不合格**：`P_plus` 落在走线**中段**（t=0.794，距端头 4.8 mm）。
  `ValidateCircuit=1` 只查连通性，查不出这个；求解器也照样给结果（S11≈1），那份 s2p **不是通道测量**。
- **改法（已落地）**：用开放源码的公开 API 删掉旧端口
  （`edb.ports[name].core.delete()`，`ansys-edb-core` 的 `LayoutObj.delete()`），
  再按文档 `create_edge_port_vertical(prim_id, point_on_edge, reference_layer=...)` 建 4 个端面端口：
  近端 2 个（TOP 焊盘底边 → `L2_GND`）、远端 2 个（L4_ART 走线顶边 → `L3_GND`）。详见
  `docs/dsp_sim/OPEN_SOURCE_REFERENCES.md`。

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
| 网络（外网） | ikuu 客户端常驻，**HTTP 代理 `127.0.0.1:7890` 可用；`7891`（socks5）实测不通**。直连 github 超时；git 必须显式走代理：`git config --global http.https://github.com.proxy http://127.0.0.1:7890` |

## 2. 本轮实测证据（都是跑出来的，不是推断）

| 项 | 结果 | 证据 |
|---|---|---|
| `TX1.aedb` 1 GHz 求解 | PASS：`ValidateCircuit=1`、**1359.2 s**、`aedt_errors=[]` | `runs/solve_TX1_full.json` |
| 导出 Touchstone | PASS：788 B，2 端口 | `results/golden_TX1.s2p` |
| **端口位置检查** | **FAIL**：`P_plus` MID_TRACE **t=0.794**；`P_minus` t=0.000 | `results/portcheck_TX1.json` |
| `TX1_port.aedb`（4 端口参数化）求解 | FAIL：`ValidateCircuit=0`，4 个端口全部 `failed to collect port geometry` | `runs/solve_TX1_port.json` |
| 模型盘点（56 个 EDB） | 只有 `cutout/TX1` 与 `solve/TX1` 有地铜但仅 2 端口；`PP_*`/`BL_*` 是 4 端口但为 component/wave 端口，结构不同 | `results/portcheck_TX1_port.json` |
| 2L 消融（上一轮） | `TX1_2L.aedb` 删层 → 端口几何失效（`ValidateCircuit=0`）；删 462 过孔不改变错误 | `runs/solve_TX1_2L_r5.json`、`runs/ablate_novias.json` |
| **公开 API 删端口** | PASS：`edb.ports[name].core.delete()`（`LayoutObj.delete()`）删完重开 `ports=[]` | `docs/dsp_sim/OPEN_SOURCE_REFERENCES.md` §2.1 |
| **4 端口端面模型** | PASS：`TX1_4p.aedb` 4 端口（`P1_N/P1_P` 近端→`L2_GND`，`P2_N/P2_P` 远端→`L3_GND`），`ValidateCircuit=1` | `runs/solve_TX1_4p.json` |
| **4 端口求解 + 打分** | PASS：7 m 26 s、s4p 1897 B；SDD11 -13.95 dB、SDD21 -0.42 dB、SCD21 -57.85 dB | `results/golden_TX1_4p.s4p`、`results/golden_TX1_4p_score.json` |
| **准静态 Zdiff** | **99.8 Ω**（50 MHz，SDD11 -36.5 dB）→ 比 95 Ω 高 5.1%，在 ±10% 内 | `results/golden_TX1_4p_dense.s4p` |
| 网格无关性 | 自适应 1 GHz/δs0.1 与 3 GHz/δs0.005 两条曲线逐点差 < 3% → 1–3 GHz 波动是物理不是数值 | `results/golden_TX1_4p_acc3g.s4p` |
| 打分 Zdiff 92.27/84.02/85.24 | **不可用**：TDR 窗口 0.039–0.117 ns 需 ≳13 GHz 带宽，实际只有 0.95/3 GHz → 见 ROUND_24 §2 | `results/*_score.json` |

## 3. 下一步（按顺序做）

1. **等 `TX1_4p.aedb` 的 1 GHz 求解结果**（已开跑：`runs/solve_TX1_4p.log`）；
   成功判据 `results/golden_TX1_4p.s4p` 字节 > 0。
2. **跑打分**：`tools/score_diff_cpwg_skrf.py --s4p results/golden_TX1_4p.s4p` → Zdiff 对 95 Ω（R75/R30 收口）。
3. **端口门禁补强**：`check_port_placement.py` 目前只认"端口点落在走线端头"，
   对 `create_edge_port_vertical` 建出来的端口会因 `reference_object=None` 走进 `ERROR`；
   按 `OPEN_SOURCE_REFERENCES.md` §2.2 的语义改成"看 `terminal_type`/`reference_layer`"（R79）。
4. 2L 复查：减层后重跑端口门禁 + `ValidateCircuit`（R74）。

> 注意："用 GUI 删端口"这条**已经不需要了**——`LayoutObj.delete()` 是公开文档 API，
> 上一轮把它写成"删不掉"是没查资料的误判（见 `OPEN_SOURCE_REFERENCES.md`）。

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
| **4 端口生成（删旧+建新）** | `runs_make_4ports.py` |
| **开源资料台账（查证记录）** | `docs/dsp_sim/OPEN_SOURCE_REFERENCES.md` |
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
| R71 | 裁切模型出 sNp | **关闭**（4 端口 s4p，1897 B） | `results/golden_TX1_4p.s4p` |
| R74 | 3 层精简模型端口失效 | OPEN（先减层后建端口） | 2L 模型 `ValidateCircuit=1` 且出 s4p |
| R75 | 裁切模型端口不合格：`P_plus` 在走线中段 t=0.79，且缺远端一对 | **关闭**（4 端口端面模型，门禁 PASS） | `runs/portcheck_TX1_4p.json` |
| R76 | "已建端口删不掉" | **关闭（误判）**：`edb.ports[name].core.delete()` 是公开文档 API | `OPEN_SOURCE_REFERENCES.md` §2.1 实测 ports=[] |
| R77 | 端口位置无门禁（`ValidateCircuit` 查不出中段端口） | **关闭**（新增 `check_port_placement.py`） | TX1 判 FAIL、端面端口模型判 PASS |
| R78 | 从 layout JSON 重铺工程失败（`CreatePolygon`，GND 多边形 4438/5425 点、net 映射成 `SIG`） | OPEN（已不需要：删端口路线走通） | 若再做：新工程端口数=0 且 `ValidateCircuit=1` |
| R79 | 端口门禁对 `create_edge_port_vertical` 端口误判 `ERROR`（`reference_object` 抛异常） | **关闭**（改读 `reference_layer`，`TX1_4p` 判 PASS，t=0.01/1.00） | `runs/portcheck_TX1_4p.json` |
| R80 | `reference_layer` 回读低一层（pyedb 0.88 传字符串而非 Layer 对象） | OPEN（低优先：s4p 物理正常） | 传 Layer 对象重建后回读一致 |
| R30 | Zdiff 与参数化模型校准 | OPEN（准静态 **99.8 Ω**，比 95 Ω 高 5.1%） | ≥45 mm 或去嵌后的校准表 |
| R81 | 实测 w=188.7 µm / gap=243.8 µm 与板级 8.2/8.8 mil 的分配差 ~10%（pitch 432.5 µm 与 17 mil 完全一致） | OPEN | 用 EDB 原生测量复核 w/gap |
| R82 | Zdiff(f)/TDR 需要带宽 ≳13 GHz 才可分辨 23.4 mm 线；现有 0.95/3 GHz 数据不足 | OPEN（决策 D2：要曲线就跑 10 GHz 带） | 10 GHz 带 s4p + 可分辨 TDR |
| R83 | 芯片 BCM87803 = 8×112G PAM-4 @ 56 GBaud → Nyquist 28 GHz，合规带 60–67 GHz；当前 3 GHz 只有 4.5% 带宽 | OPEN | 见 `docs/dsp_sim/CHIP_BAND_ANALYSIS.md` |
| R84 | 8 层裁切（462 过孔）跑到 67 GHz 内存不可行；>30 GHz 必须波端口（DSP-T07） | OPEN | 67 GHz 用 ≤5 mm 局部或 2L 模型 + 波端口 |
| R85 | 逐线波端口几何不成立（端口面过宽 → 失配；"S31=0.995"实为插入损耗，非短接） | **关闭**：差分波端口已跑通 0.05–40 GHz，Zdiff 99.57 Ω、SDD11 -24.8 dB | `results/TX1_diffport_40g.s4p` |
| R86 | 打分器/分析脚本默认端口配对 (1,2)(3,4)，遇到 (1,3)(2,4) 会把插入损耗当串扰 | 部分关闭：`tools/plot_sdd_svg.py` 支持 `--pairs`；打分器仍只认一种 | 打分前先读 `! Port[n]` 并显式给配对 |
| R87 | 损耗预算比实测高 40%（G7 loss_ratio 0.598） | OPEN | ratio 回到 0.8–1.4 |

> 交接原则：**每一轮以证据（ValidateCircuit 输出 / s4p / Zdiff）收口**，不把 `analyze=True` 当成功。
> 新增一条：**先过端口门禁再求解**——一个中段端口能让 22 分钟求解和 788 B s4p 全部变成废数据。
> 核心约束：**先查资料，不要猜**。API 用法/报错先查 `.deps` 里的开源源码与官方文档，
> 结论连同出处记入 `docs/dsp_sim/OPEN_SOURCE_REFERENCES.md`；本轮"端口删不掉"就是没查资料的误判。
> 停滞判据：`ansysedt` CPU 长期 < 10 s **且** `hf3d.exe` 不在/不增长、无 sNp；
> 真正干活的是 `ENSCOMENGINE.exe` 拉起的 `hf3d.exe`，只看 `ansysedt` 会误判。

| R89 | setup 里声明差分对 | **关闭**：builder 的 _define_differential_pairs 已声明，导出即混合模（Diff/Comm 端口） | build.json 的 differential_pairs + s4p 端口头 |
| R92 | 打分器把混合模导出当单端再变换一次 | **关闭**：按端口名自动识别，历史数据已重算并更正 §11 | score_channel_mixed_mode.py 的 mixed-mode 分支 |

## 参数化通道目标 — 收尾状态（第 10 轮）

**已交付（产物级证据）**：spec→37 变量重建、20 mm/50 mm 求解+导出+混合模打分（均 PASS）、
参数扫描 3 变体 + 残桩/背钻 2 变体（均 PASS）、W12 工作流注册、审计 193 项、
50 mm 可引用基线（Zdiff 97.6 Ω / SDD11 -18 dB / SDD21 -1.0 dB / SCD21 -45.3 dB）、
残桩参数（0.64→0.04 mm，SCD21 -27.2→-41.3 dB）。

**未完成（唯一）**：line 的**弯折**（R93）。两次实现均被证伪并留档：
1. 侧向 dogleg → 两网络 jog 在过孔列重叠（短路）；
2. 现成 un_param_pair.py 45° 折线 → 导出 SDD11≈0 dB、SDD21 -74 dB（端口与走线未连上）。

**下一步（R93 的实现清单，按序）**：
1. 转角几何：a/b 在 x 方向分开 ±pitch/2，各自 90° 转 +y（先不做过孔，纯走线验证端口）；
2. 端口朝向参数化：_build_ports 支持 orientation="XZ"（法向 +y），参考面跟随；
3. 残桩/背钻那轮的经验直接复用：平面开槽（clear_L*）、表达式与数值一致（Bd 的教训）；
4. 验收：ValidateCircuit 通过 + 转角处两网络最小间距 > 0 + SDD21 ≥ -1 dB @10 GHz、SCD21 ≤ -22 dB；
5. 然后才是转角+过孔组合（R93 的完整形态）。

## 3. 日志体系（2026-12-13 收敛完成）

| 要查什么 | 去哪 |
|---|---|
| 五类日志的字段规范 | `docs/dsp_sim/LOG_CONVENTIONS.md` |
| 全量日志清单与符合度 | `docs/dsp_sim/LOG_INDEX.md` |
| 每次尝试（含失败/更正） | `docs/dsp_sim/PARAM_ATTEMPT_LOG.md` |
| 人工介入（kill 进程/删锁/删脚本…） | `docs/dsp_sim/MANUAL_INTERVENTION_LOG.md` |
| 环境（AEDT/pyaedt/许可/核数） | `docs/dsp_sim/ENV_LOG.md` + `runs/env_snapshot.json` |
| 130 份轮次报告导航 | `docs/dsp_sim/ROUND_INDEX.md` |
| 单次运行的 manifest + 阶段日志 | `projects/Diff_Via_Sim/runs/<run_id>/` |
| 旧运行记录的规范化字段 | `projects/dsp_cpwg_baseline/runs/legacy_index.json`（原文不改） |
| 门禁 | `python tools/workflows/check_all.py --no-smoke`（W0 → **W13 日志规范** → W7） |

**规矩**（别再退回散落状态）：

1. 新运行必须走 W12（自动写 `runs/<run_id>/manifest.json` + `logs/`）；
2. 每次尝试（含失败）在 `PARAM_ATTEMPT_LOG.md` 加一行，负面结论进"别再做"；
3. 任何人工操作当天记 `MANUAL_INTERVENTION_LOG.md`，必须写 `reproducibility_impact`；
4. 新增轮次报告后重跑 `build_round_index.py`，新增证据后重跑 `build_evidence_index.py`；
5. 换 AEDT/pyaedt 版本重跑 `log_env_snapshot.py` 并在尝试日志记一行。
