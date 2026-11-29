> 归档（只读）：本文档已被 `docs/via/` 下的受治文档取代，仅作历史证据；不作为事实源。

# 差分过孔参数化建模 — 建模说明与正确性审查

- 模型工程：`projects/Diff_Via_Sim/model/diff_via_channel.aedt`（HFSS 2026.1，Terminal 求解）
- 参数单一真源：`projects/Diff_Via_Sim/model/diff_via_channel_spec.json`
- 解析几何 + 审计：`src/simads/hfss/via_channel.py`、`tools/hfss/audit_diff_via_channel.py`
- AEDT 建模：`tools/hfss/build_diff_via_channel.py`
- 产物：`diff_via_channel_audit.json`（解析审计）、`diff_via_channel_build.json`（建模+回读+校验）
- 审查日期：2026-11-25

## 0. 需求

顶层 30 mm 差分线 → 差分过孔 → 底层 30 mm 差分线，合计 60 mm；叠层、材料、过孔与求解口径沿用《Ansys HFSS 过孔互连仿真及优化》讲义。

## 1. 结论

| 检查面 | 结果 | 证据 |
|---|---|---|
| 叠层/坐标递推 | 通过 | 6 铜 + 5 介质 = 64.4 mil = 1.63576 mm，层间零间隙零重叠 |
| 解析几何审计（30 项） | 通过 | `diff_via_channel_audit.json`，0 failed |
| AEDT 实体回读对账 | 通过 | 40/40 实体包围盒与解析值偏差 ≤ 1e-4 mm |
| HFSS Validation Check | 通过 | `validation_check: true` |
| 端口/端子/差分对 | 通过（修正后） | 每端口 2 个端子，`Diff_port1`/`Diff_port2` 差分对各 1 对 |
| 阻抗是否为 100 Ω | **未验证** | 仅有解析初值 100.0 Ω（±10% 量级），需 TDR/Sdd 仿真确认 |
| 全波求解 | **未执行** | 只做建模与校验，未跑 0–38 GHz 扫频 |

**一句话**：几何与激励结构已按需求建成并通过独立对账，但“100 Ω 差分阻抗”目前只是解析估计，尚未由仿真闭环。

## 2. 输入参数与出处

| 参数 | 取值 | 出处 / 说明 |
|---|---|---|
| 层数 | 6（L1…L6） | 讲义 p9–p18 |
| 铜厚 | 1.4 mil | p11 对话框求值 1.4 mil、p20 `L6_Cond_Elevation=64.4 mil` 反算自洽；p11 正文“1.8 mil”为旧值，未采用 |
| 介质厚 | 11.2 mil/层 | 由 64.4 = 6×1.4 + 5×11.2 反算 |
| 板厚 | 64.4 mil = 1.63576 mm | 同上 |
| 介质 | M6，Dk 3.5、Df 0.005 | p16 建 R-5575G(3.5/0.005)，p5 称 M6；本模型统一为 M6 |
| 钻孔/焊盘/反焊盘半径 | 5 / 9 / 28.5 mil | p19–p31 |
| 差分孔间距 | 29.8 mil（±14.9） | p20 `Via_y=-14.9 mil` |
| 板宽 / 线长 | 6 mm / 30+30 mm | 板宽为本次新增；线长按需求 |
| 目标差分阻抗 | 100 Ω | p5、p52–p55 |
| 求解 | Terminal，16 次迭代、ΔS 0.005，0–38 GHz 401 点插值扫频 | p45–p49 |

### 与讲义对账时发现的口径问题

1. **p10 高程公式缺符号**：`L1_Cond_Elevation = L1_Cond_Thickness + 0` 得到 +1.4 mil，但实际坐标用的是 −1.4 mil。本模型把 z 定义为“L1 上表面为 0、向下为负”，公式改为 `z_n = z_{n-1} - t`。
2. **p10 `L2_Die_Elevation` 写成 `L1_Cond_Elevation + L1_Die_Thickness`**，应为 `L2_Cond_Elevation + L2_Die_Thickness`（PPT 该行亦标红）。
3. **p21/p22 上下焊盘同名 `Via1_1_p`**：本模型按层命名 `pad_L1_*` / `pad_L6_*`，避免冲突。
4. **无 NFP**：讲义只建 L1/L6 焊盘，本模型一致（无内层非功能焊盘）。
5. **无残桩**：L6 为末层，L1→L6 通孔在 L6 焊盘终止，stub = 0。

## 3. 叠层与坐标

z=0 为 L1 铜箔上表面，向下为负。

| 层 | 类型 | z_top (mm) | z_bottom (mm) | 厚度 (mm) |
|---|---|---|---|---|
| L1 | copper | 0.000000 | −0.035560 | 0.03556 |
| D1 | dielectric | −0.035560 | −0.320040 | 0.28448 |
| L2 | copper | −0.320040 | −0.355600 | 0.03556 |
| D2 | dielectric | −0.355600 | −0.640080 | 0.28448 |
| L3 | copper | −0.640080 | −0.675640 | 0.03556 |
| D3 | dielectric | −0.675640 | −0.960120 | 0.28448 |
| L4 | copper | −0.960120 | −0.995680 | 0.03556 |
| D4 | dielectric | −0.995680 | −1.280160 | 0.28448 |
| L5 | copper | −1.280160 | −1.315720 | 0.03556 |
| D5 | dielectric | −1.315720 | −1.600200 | 0.28448 |
| L6 | copper | −1.600200 | −1.635760 | 0.03556 |

## 4. 差分线截面

pitch 由过孔间距固定为 0.7569 mm，因此间隙不是自由量：`gap = pitch − w`。用 Hammerstad–Jensen 单端阻抗 + 耦合修正 `Zdiff = 2·Z0·(1 − 0.48·exp(−0.96·s/h))` 反解宽度：

| 量 | 值 |
|---|---|
| 线宽 w | 0.4629 mm（18.2 mil） |
| 间隙 s | 0.2940 mm（11.6 mil） |
| pitch | 0.7569 mm（29.8 mil） |
| 解析 Zdiff | 100.00 Ω |

> 该公式在 s/h ≈ 1 时误差可达 ±10%，且未计入阻焊、铜箔粗糙度与有限板宽。**必须用 TDR/Sdd11 复核后再定版。**

## 5. 建模实现

- **33 个 HFSS 设计变量**：`Cu_t`、`Die_h`、`Board_t`、`L_total`、`L_top`、`W_board`、`Via_r`、`Pad_r`、`Anti_r`、`Pitch`、`Trace_w`、`Trace_gap`、`Via_x`、`Gnd_*`、`Air_m`、`Air_h`、`Port_h`、`Port_w`，以及 12 个层界高程 `z0…z11`（后一个由前一个递推）。
- **49 个初始实体**：5 介质 + 4 平面 + 4 条差分线 + 2 钻孔/2 铜柱/4 焊盘 + 反焊盘（2 圆柱 + 1 长圆槽）+ 4 地孔柱/16 地孔焊盘 + 空气盒。
- **9 次 subtract + 1 次工具清理**：L2–L5 各减一次长圆反焊盘；5 层介质各减一次钻孔（含 4 个地孔）；随后删除 9 个工具实体，成模 40 个实体。
- **边界**：空气盒（x 0–60 mm，y ±13 mm，z −11.64…+10 mm）赋辐射边界。
- **端口**：x=0 与 x=60 两个波端口片，各覆盖两条差分线与参考平面；用 `AutoIdentify` + 参考导体生成 2 个端子。**每个波端口片内含 2 个 terminal，因此 S 参数是 4 端口网络**（`port1_T1`、`port1_T2`、`port2_T1`、`port2_T2`），可按 4×4 终端 S 矩阵后处理出 Sdd11 / Sdd21 / Scc / Scd；同时定义了 `Diff_port1`/`Diff_port2` 两个差分对（差模 100 Ω / 共模 25 Ω）便于直接在 HFSS 里看混合模结果。

> 说明：2 个波端口边界 = 4 个电气端口。如果后续需要 4 个**独立波端口**（P1…P4，每个走线一个），只需把 `via_channel.py` 的端口计划从“每端一个覆盖双线的片”改成“每端两个只覆盖单线的窄片”，其余不变。

## 6. 正确性审查

### 6.1 解析审计（不依赖 AEDT）

`tools/hfss/audit_diff_via_channel.py` 在纯 Python 下重算几何并做 30 项检查，全部通过。覆盖：

- **S 叠层**：总厚求和、层间连续性、信号层位置（L1 顶=0、L6 底=−板厚）。
- **V 过孔**：半径序（钻<盘<反）、环宽（盘−钻=4.00 mil）、反焊盘余量（19.50 mil）、双孔焊盘间隙（0.2997 mm）、**反焊盘必须用长圆槽**（pitch 0.757 < 2·anti_r 1.448，两圆必然相交）、槽长与孔径一致、槽外缘不出板（1.1024 < 3.0 mm）、铜柱贯穿全板、无残桩。
- **L 差分线**：间隙为正、解析阻抗落在目标 ±10%、30+30=60 mm、线端伸入焊盘。
- **P 端口**：端口高度 ≥3×介质厚（port1 1.04 mm≈3.6h、port2 1.32 mm≈4.6h）、横向覆盖两条线、**端口 z 范围同时包住本层铜与参考平面**、端口片落在空气盒边界上。
- **G 地孔**：地孔到反焊盘边缘 1.358 mm、在地孔/板宽内、L2–L5 四层全连通（顶层 L1 微带参考 L2、底层 L6 微带参考 L5，没有地孔则回流断开）。
- **B/A/E 包络**：所有铜/介质实体都在板内、空气盒包住整板、信号层铜与介质无非预期体积重叠。

### 6.2 AEDT 回读对账

建模后用 `Object3d.bounding_box` 把 40 个实体逐个读回，与解析计划的包围盒比对：**40/40 一致，最大偏差 ≤ 1e-4 mm**。这是“解析模型”和“实际建出的模型”之间的独立交叉验证，可捕捉单位、表达式、布尔运算导致的漂移。

端口片同样纳入回读断言：`port1`/`port2` 包围盒与计划值偏差 **0.000000 mm**（`sheet_match: true`）。

再用体积做第二重交叉验证（几何正确则体积必然对得上）：

| 实体 | HFSS 体积 (mm³) | 手算 | 一致性 |
|---|---|---|---|
| `diel_1` | 102.326 | 60×6×0.28448 − 6×π×0.127²×0.28448 = 102.410 − 0.086 = 102.324 | ✔ |
| `plane_L2` | 12.704 | 60×6×0.03556 − (长圆槽面积 2.742 × 0.03556) = 12.802 − 0.0975 = 12.704 | ✔ |
| `trace_L1_a` | 0.4938 | 30×0.4629×0.03556 = 0.4939 | ✔ |
| `barrel_a` | 0.08289 | π×0.127²×1.63576 = 0.08290 | ✔ |

体积关系同时证明了布尔运算确实生效（介质少了 6 个钻孔、平面少了长圆反焊盘），而不只是“看起来对”。

### 6.3 HFSS 自检

`ValidateFullDesign` 返回 `true`（端口、边界、材料、求解设置均无冲突）。

激励链：`port1_T1/port1_T2`、`port2_T1/port2_T2` 各两个端子，`Diff_port1`、`Diff_port2` 差分对均创建成功（差模 100 Ω / 共模 25 Ω）。

### 6.4 本轮发现并修复的建模缺陷

| # | 现象 | 根因 | 处理 |
|---|---|---|---|
| 1 | 首次建模报 `'Materials' object has no attribute 'materials'` | PyAEDT 1.3 材料集合接口变化 | 改用 `material_keys` + `add_material` |
| 2 | 两个端口共用同一个 z 范围 | 只按 port1（L1/L2）建模，port2 实际在 L6/L5，板底一侧完全没被端口覆盖 | 端口按各自所在面单独定义 z 范围与参考层 |
| 3 | 端口只识别到 0/1 个端子 | `create_rectangle(orientation="X")` 实际生成 **XZ 平面（法向 Y）**，端口片竖在板内、根本没切断走线 | 改为 `orientation="YZ"`；并在回读中加入端口片包围盒断言 |
| 4 | 反复构建后布尔报 “part not found” | 复用了上次保存的工程，对象重名 | 增加 `--fresh`（默认重建前删除工程/结果目录） |
| 5 | 端口片与解析值差 0.03556 mm | port2 计划用 L6 上表面、表达式用 L6 下表面 | 统一到 L6 下表面（更完整地包住走线） |

其中 **#3 是真正的致命错误**：端口片方位错了，模型仍然能通过 Validation Check，但两端没有激励，任何 S 参数都无意义。这也说明仅靠“Validation Check 通过”不足以判定建模正确——必须回读几何并核对端口。

## 7. 仍未闭合 / 已知风险

1. **阻抗未闭环**：解析 100.0 Ω 是初值；建议先跑一次 0–38 GHz 插值扫频，看 TDR（@10 ps）是否落在 95–105 Ω，再决定是否调 w 或用讲义的反焊盘扫描（26.5→29.5 mil）。
2. **未建模项**：阻焊/盖油、铜箔粗糙度、NFP、背钻、地平面开窗（本模型 L1/L6 只有走线，无地铺铜），以及讲义 p40 的“掏空区介质填充”。
3. **地孔焊盘与平面重叠**：地孔焊盘（r=9 mil）与 L2–L5 平面是同类铜的重叠体，HFSS 可正常求解，但若开启 Design Intersection Check 会报互相穿插；如需干净模型应做 Union。
4. **60 mm 长线 + 1.4 mil 薄铜 + 0–38 GHz**：网格量很大，单次求解预计数十分钟到小时级，尚未实测。
5. **端口在辐射边界上**：当前端口片与空气盒 x 面共面（HFSS 允许且 Validation 通过）；若后续出现端口模式收敛问题，可改用端口盖 PEC 帽或外移空气盒。

## 8. 复现命令

```powershell
# 纯解析审计（不需要 AEDT）
$env:PYTHONPATH="D:\Work\SIM\ADS_AUTO_SIM\src"
C:\Users\10447\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe `
  tools\hfss\audit_diff_via_channel.py `
  --spec projects\Diff_Via_Sim\model\diff_via_channel_spec.json `
  --out  projects\Diff_Via_Sim\model\diff_via_channel_audit.json

# 建模 + 回读 + Validation Check（需要 AEDT 许可）
D:\Microsoft\uv-venvs\ads-automation\Scripts\python.exe `
  tools\hfss\build_diff_via_channel.py `
  --spec    projects\Diff_Via_Sim\model\diff_via_channel_spec.json `
  --project projects\Diff_Via_Sim\model\diff_via_channel.aedt `
  --out     projects\Diff_Via_Sim\model\diff_via_channel_build.json
```

## 附录：环境问题（与模型无关，但阻塞了本次建模）

本机 `niLxiDiscovery.exe`（NI LXI Discovery 服务，自启动）长期占用 **TCP 0.0.0.0:1055**，而 Ansys 许可证文件写死 `SERVER localhost … 1055`，导致 `ANSYS_License_Manager` 每次开机都因端口被占而失败（系统日志 Service Control Manager 7000/7009，45 s 超时）。表征是：AEDT 能启动，但插入 HFSS 设计时 `active_design` 返回 None。

**自启动方案（用户级，无需管理员）**：

| 组件 | 位置 | 作用 |
|---|---|---|
| `tools/env/start_ansys_license.ps1` | 仓库 | 幂等启动器：加文件锁 → 检查 10570 → 复制许可证改端口 → 起 `lmgrd` → 等端口就绪 → 写日志 |
| HKCU Run 项 `AnsysLicenseDaemon10570` | 注册表 | 登录时触发启动器 |
| 启动文件夹快捷方式 | `%APPDATA%\…\Startup` | 第二触发点（两个触发点同时到达时由文件锁保证只起一份） |
| `tools/env/ansys_license_autostart.ps1` | 仓库 | `-Action install / remove / status`，一条命令装/卸/查 |
| 用户环境变量 `ANSYSLMD_LICENSE_FILE=10570@localhost` | HKCU | 让 AEDT 去 10570 取许可（覆盖机器级 1055） |

冷启动验证：杀掉 `lmgrd` → 端口归零 → 按 Run 项命令启动 → 3 s 内 10570 就绪 → 建模/求解均正常。

彻底修复（需管理员，推荐）：`tools/env/fix_ansys_license_port.ps1` —— 停用 NI LXI 自启、启动 `ANSYS_License_Manager`、校验 1055，之后即可删掉上面的用户级绕过。
