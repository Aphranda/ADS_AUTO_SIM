# 攻坚目标 ROUND 21 汇报（cutout 求解打通：1 GHz 22 m 39 s 出 s2p；卡点转为端口结构）

## 0. 上轮下一步复议

| 上轮建议 | 结论 | 处置 |
|---|---|---|
| 先跑 `TX1_2L.aedb` 低频求解 | 已跑 | 失败原因不是"停滞"，是叠层/端口结构问题，见 §2 |
| 逐个减：先删地缝合孔，再删 GND 多边形 | 已做前一步 | 删 462 个过孔后**同样报错** → 过孔被排除 |
| 停滞判据 `ansysedt` CPU < 10 s | 判据本身有缺陷 | 真正干活的是 `hf3d.exe`（`ENSCOMENGINE.exe` 拉起），只看 `ansysedt` 会误判 |

## 1. 本轮实测

| 测试 | 结果 |
|---|---|
| `TX1.aedb`（8 层裁切，1 GHz 自适应） | **PASS**：打开 6.6 s、`ValidateCircuit=1`、解 **22 m 39 s**（1359 s）、`aedt_errors=[]` |
| 导出 Touchstone | **PASS**：1 次成功、788 B、2 端口 → `results/golden_TX1.s2p` |
| `TX1_2L.aedb`（旧版：非保留层全删，含介质） | FAIL：`process hf3d error: Failure in processing solution for output` |
| 同上 + 删掉全部 462 过孔 | FAIL：同一句报错 → **与过孔无关** |
| 新版减层（只减铜、保留全部介质，z 不变） | FAIL：`The edge port geometry is no longer valid or is incompatible with the port type: P_plus/P_minus`，`ValidateCircuit=0` |
| 删旧端口再重建 | 阻塞：pyedb 0.88(gRPC) 无删端口 API；pyaedt 1.10 该 build 无 `DeleteExcitations` |

## 2. 判读

1. **"cutout 求解停滞"是误判**。19:22 那次 `TX1.aedb` 其实解完了（13 m 58 s），死的是随后
   `export_touchstone`（pyaedt 在**设计无变量**时会去 `dir()` 一个 None）；19:38 的复跑则卡在
   AEDT 启动。本轮先建 `dummy_len` 变量再求解/导出，一次通过。
2. **旧版减层把介质层一起删了**。`TX1_2L.aedb` 的叠层只剩 `TOP/L3_GND/L4_ART` 三层裸铜、**零介质**，
   铜层贴铜层；这种模型 `ValidateCircuit` 仍返回 1，但求解器在输出处理阶段直接报错。
3. **只减铜、留介质后叠层合法了，但端口失效**。3D Layout 的 edge port 端口面是按旧切面生成的，
   一旦删层（即使 z 不变）就不再匹配新切面；删层后必须**重建端口**。
4. **裁切模型只有 2 个端口**（近端 `P_plus`/`P_minus`，net `D1_TX1_IN±`），
   `tools/score_diff_cpwg_skrf.py` 需要 4 端口（它按端口 1/2 与 3/4 做混合模变换），
   在 2 端口数据上直接 `IndexError`。所以 **Zdiff 缺的是远端端口，不是求解**。

## 3. 结论

- 求解与导出链路：**通**（`runs_solve_cutout.py` 全流程，含 AEDT `-Logfile` 抓错误）。
- 自适应频率：默认 5 GHz，必须显式写进 `AdaptiveSettings` 才是"1 GHz 求解"（本轮已改并验证）。
- 2L 精简：**顺序错了**——必须"先减层、后建端口"，不能在已有端口的模型上删层。
- Zdiff：需要 4 端口（远端一对），参数化模型 `golden/run/TX1_port.aedb` 已有 4 端口可作校准目标。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 环境 | 冒烟模型 | PASS（108.1 s，`runs/smoke.json`） |
| cutout 求解 | 出 sNp | **PASS**（`results/golden_TX1.s2p`，788 B） |
| 端口/校验 | `ValidateCircuit=1` | PASS（TX1）；FAIL（旧 2L，端口失效） |
| Zdiff | 4 端口 + `score_diff_cpwg_skrf.py` | FAIL（只有 2 端口，见 R75） |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| **R75** | 裁切模型只有输入侧 2 端口，缺远端端口对 | OPEN（首要，卡 Zdiff） |
| **R74** | 3 层精简模型删层后端口失效（顺序问题） | OPEN（先减层后建端口） |
| R73 | "cutout 求解停滞" | **关闭**（误判，见 §2） |
| R71 | 裁切模型求解出数 | **关闭**（788 B s2p） |
| R70 | 整层导出缺过孔 | **关闭**（354 是 layout JSON 口径，EDB 实际 462） |
| R30 | Zdiff 与参数化模型校准 | OPEN（依赖 R75） |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 求解证据 | `runs/solve_TX1_full.json`（analyze=true，1359.2 s） |
| 导出证据 | `results/golden_TX1.s2p`（788 B）、`runs/export_TX1.log` |
| 2L 消融矩阵 | `runs/solve_TX1_2L_r2.json`、`runs/ablate_novias.json`、`runs/solve_TX1_2L_r5.json` |
| EDB 复核 | `runs/inspect_TX1_2L.json`（3 层 / 24 图元 / 462 过孔 / 2 端口） |
| 减层修复 | `runs/reduce_layers.json`、`tools/layout/reduce_layers.py` |

## 7. 下一步

1. 在 `TX1.aedb` 上补远端一对端口（4 端口），`ValidateCircuit=1` 后 1 GHz 求解 → 出 s4p → 跑打分；
2. 2L 用无端口几何（`golden/run/TX1_HTX1_golden_layout.aedb`）先减层再建端口；
3. 端口就位后与参数化模型 `TX1_port.aedb` 的 4 端口结果做 Zdiff 对照（R30）。

## 8. 收口清单

- 用 1 GHz 自适应 + `dummy_len` 变量把裁切模型解完并导出（22 m 39 s，788 B）
- 消融证明过孔不是求解失败原因（删 462 孔仍报同一句错）
- 定位旧版减层真正缺陷：介质层被删，叠层变"裸铜贴裸铜"
- 修好 `reduce_layers.py`（只减铜/可保留介质），并证明删层会让端口失效
- 明确下一步两条：补远端端口（Zdiff）、2L 先减层后建端口
