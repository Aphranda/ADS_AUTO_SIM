# 交接单：DSP golden 模型低频求解（2026-12-12 晚，本轮已实测更新）

## 0. 一句话状态

**求解链路已经打通，卡点不在求解器**：裁切模型 `TX1.aedb` 在 1 GHz 下 **22 分 39 秒解完**并成功导出
`results/golden_TX1.s2p`（788 B，2 端口）。之前记的"cutout 求解停滞"是误判——那两次会话分别死在
"导出崩（pyaedt 空变量 bug）"和"启动挂起"，求解本身是好的。

现在真正缺的是两件**结构**事：

1. 裁切模型只有输入侧 2 个端口（`P_plus`/`P_minus`，net `D1_TX1_IN±`），**出不了 SDD21/Zdiff**；
   要 Zdiff 必须有 4 端口（远端再来一对）。
2. 3 层精简模型 `TX1_2L.aedb` 删层后**端口几何失效**（`ValidateCircuit=0`），必须先减层、后建端口；
   顺序反了就无解。

## 1. 环境（务必先确认，否则一切白搭）

| 项 | 状态 / 做法 |
|---|---|
| 仓库 | **`D:\Work\ADS_AUTO_SIM`**（不要用 E 盘旧路径 `E:\14.OVLWork\OVLINK_REVIEW`） |
| 源板卡 | `D:\Work\DSP\Data\800G_87803_1291434\800G_87803_1291434-24.1.aedb` |
| Python | `D:\Aphranda\Python\python.exe`；`$env:PYTHONPATH="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"` |
| AEDT | `$env:ANSYSEM_ROOT261="D:\Hardware\ANSYS\ANSYS Inc\v261\AnsysEM"`（2026.1） |
| 许可 | 端口 **1055@localhost**，`lmgrd` + `ansyslmd` 常驻；hostid 绑 **WLAN MAC `B0-DC-EF-B8-9F-66`**（旧单写的 `...9F6E` 是错的） |
| 已知坑 1 | pyaedt 1.10：设计里**没有变量**时导出会抛 `'nonetype' object is not iterable on _get_var_list_from_aedt`；开跑先 `app["dummy_len"]="1mm"` 即可 |
| 已知坑 2 | HFSS 3D Layout 的**自适应频率**在 `setup.props["AdaptiveSettings"]["SingleFrequencyDataList"]["AdaptiveFrequencyData"]`，默认 `5GHz`；只设 `setup.props["Frequency"]` 只改扫描范围，网格仍在 5 GHz 自适应 |
| 已知坑 3 | Touchstone 扩展名必须与端口数一致（2 端口写 `.s2p`）；写 `.s4p` 会被 scikit-rf 当 4 端口解析并报 shape 错 |

## 2. 本轮实测证据（都是跑出来的，不是推断）

| 项 | 结果 | 证据 |
|---|---|---|
| `TX1_2L.aedb` 只读复核 | 3 层（TOP/L3_GND/L4_ART，**无介质层**）、24 图元、462 过孔、2 端口 | `runs/inspect_TX1_2L.json` |
| `TX1.aedb` 1 GHz 求解 | **PASS**：打开 6.6 s、`ValidateCircuit=1`、解 **22 m 39 s** | `runs/solve_TX1_full.json` |
| `TX1.aedb` 导出 Touchstone | **PASS**：1 次成功，788 B，2 端口 | `results/golden_TX1.s2p` |
| 2 层精简 + 1 GHz（原始做法：所有非保留层全删） | FAIL：`process hf3d error: Failure in processing solution for output` | `runs/solve_TX1_2L_r2.json` |
| 同上但删掉全部 462 过孔 | FAIL，同样报错 → **过孔不是原因** | `runs/ablate_novias.json` |
| 只减铜层、保留全部介质（z 不变） | FAIL：`The edge port geometry is no longer valid ... P_plus/P_minus`，`ValidateCircuit=0` | `runs/solve_TX1_2L_r5.json` |
| 用现有工具删端口再重建 | 阻塞：pyedb 0.88(gRPC) 无删端口 API，pyaedt 1.10 该 build 也没有 `DeleteExcitations` | `runs/ports_2l.json` |

**结论链**：v1 版本的 `reduce_layers.py` 把介质层一起删了 → 叠层变成"裸铜贴裸铜"，没有介质 →
求解器在输出处理阶段报错；改成"只减铜、留介质"后求解器认了叠层，但**删层让端口面不再匹配新切面** →
端口报失效。所以 2L 的正解是**先减层、后建端口**（或直接在无端口的模型上做减层）。

## 3. 下一步（按顺序做）

1. **补远端端口**（最高优先，决定能不能出 Zdiff）：裁切模型现在只有近端一对端口；
   参数化模型 `golden/run/TX1_port.aedb` 已有 4 端口（`P1_P/P1_N/P2_P/P2_N`）可作对照与校准目标。
2. **2L 正确顺序**：拿无端口的几何（`golden/run/TX1_HTX1_golden_layout.aedb` 端口数为 0）→ 减层
   （`tools/layout/reduce_layers.py --reference L3_GND --keep-dielectrics`）→ 再建端口
   （`tools/workflows/edb_ports_make.py` 那套 `create_edge_port_on_polygon`）→ `ValidateCircuit=1` → 求解。
3. 端口建好后按"4 端口 → `tools/score_diff_cpwg_skrf.py` → Zdiff"收口。

## 4. 关键文件索引

| 用途 | 路径 |
|---|---|
| 通用求解+导出（带 AEDT `-Logfile` 抓错误） | `runs_solve_cutout.py` |
| 已解工程只补导出（不重解） | `runs_export_only.py` |
| 只读复核 EDB（层/图元/过孔/端口） | `runs_inspect_2l.py` |
| 消融副本生成（删过孔/GND） | `runs_ablate_2l.py` |
| 减层（已修：只减铜、留介质） | `tools/layout/reduce_layers.py` |
| 端口生成（EDB） | `tools/workflows/edb_ports_make.py` |
| 打分（需 4 端口） | `tools/score_diff_cpwg_skrf.py` |
| 本轮报告 | `docs/dsp_sim/ROUND_21_SOLVE_REPORT.md` |

## 5. 新会话第一件事

```powershell
cd D:\Work\ADS_AUTO_SIM
$env:PYTHONPATH="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"
$env:ANSYSEM_ROOT261="D:\Hardware\ANSYS\ANSYS Inc\v261\AnsysEM"
# 1) 先确认链路（只导出，不重解，约 30 s）
& D:\Aphranda\Python\python.exe -u runs_export_only.py `
    projects\dsp_cpwg_baseline\golden\run\cutout\TX1.aedb LOW SwLOW `
    projects\dsp_cpwg_baseline\results\golden_TX1.s2p
# 2) 再动端口：补远端一对，凑成 4 端口后跑 score_diff_cpwg_skrf.py
```

## 6. 残余编号（与 ROUND 报告一致）

| ID | 内容 | 状态 | 复验判据 |
|---|---|---|---|
| R72 | 会话/许可卡死 | 关闭（重启+绑 WLAN MAC 后冒烟 108 s） | `runs/smoke.json` verdict=PASS |
| R73 | "cutout 模型求解停滞" | 关闭（误判：实为导出崩 + 启动挂起） | `runs/solve_TX1_full.json` analyze=true, solve_s=1359 |
| R71 | 裁切模型求解出数 | 关闭 | `results/golden_TX1.s2p` 788 B |
| R70 | 整层导出缺过孔 | 关闭（354 是 layout JSON 口径，EDB 实际 462） | `runs/inspect_TX1_2L.json` vias=462 |
| R74 | 3 层精简模型端口失效 | OPEN（顺序错：应先减层后建端口） | 2L 模型 `ValidateCircuit=1` 且出 s2p |
| R75 | 裁切模型只有 2 端口，缺远端 | OPEN（首要） | 4 端口 s4p + `score_diff_cpwg_skrf.py` 出 Zdiff |
| R30 | Zdiff 与参数化模型校准 | OPEN（依赖 R75） | `score.json` 中 Zdiff 与 95 Ω 对照 |

> 交接原则：**每一轮以证据（ValidateCircuit 输出 / s4p / Zdiff）收口**，不把 `analyze=True` 当成功。
> 停滞判据：`ansysedt` CPU 长期 < 10 s **且**求解子进程 `hf3d.exe` 不存在或无增长、无 s4p；
> 只看 `ansysedt` 的 CPU 会误判——真正干活的是 `ENSCOMENGINE.exe` 拉起的 `hf3d.exe`。
