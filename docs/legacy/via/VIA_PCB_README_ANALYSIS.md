> 归档（只读）：本文档已被 `docs/via/` 下的受治文档取代，仅作历史证据；不作为事实源。

# 差分过孔通道 — PCB（HFSS 3D Layout）模型

## 为什么换模型

上一版用 HFSS **3D Modeler**（任意 box/cylinder）搭的，几何虽然自洽，但不是 PCB 建模流程：没有层叠（stackup）概念、没有按层图元、没有 EDB，后续无法和项目里其他板级流程（`simads.hfss.build` / 3D Layout / AEDB）对接。

本版改成仓库既有的 **HFSS 3D Layout** 流程：

```
config/stackups/M9_6L_1P6MM.json        层叠 + 材料
        │
        ▼
tools/hfss/build_diff_via_pcb.py        生成 layout JSON → 建 3D Layout 设计
        │
        ▼
simads.hfss.build.build_hfss_layout_project   reset_stackup_from_config + create_geometry + setup/sweep
```

## 板材与层叠

- 板材 **M9**（Panasonic MEGTRON 9），Dk 3.1 / Df 0.002 —— 公开典型值，**Release 前需用厂家 datasheet 替换**。
- 六层常规层叠，成品 1.6 mm，自下而上：

| 序号 | 层名 | 类型 | 厚度 (mm) | 材料 |
|---|---|---|---|---|
| 1 | ETCH_BOTTOM | 铜（1 oz） | 0.035 | copper |
| 2 | DIEL_PP_BOTTOM_M9 | 半固化片 | 0.105 | M9_PP |
| 3 | INNER4 | 铜（H oz） | 0.0175 | copper |
| 4 | DIEL_CORE_BOTTOM_M9 | 芯板 | 0.52 | M9_CORE |
| 5 | INNER3 | 铜（H oz） | 0.0175 | copper |
| 6 | DIEL_PP_MIDDLE_M9 | 半固化片 | 0.21 | M9_PP |
| 7 | INNER2 | 铜（H oz） | 0.0175 | copper |
| 8 | DIEL_CORE_TOP_M9 | 芯板 | 0.52 | M9_CORE |
| 9 | INNER1 | 铜（H oz） | 0.0175 | copper |
| 10 | DIEL_PP_TOP_M9 | 半固化片 | 0.105 | M9_PP |
| 11 | ETCH_TOP | 铜（1 oz） | 0.035 | copper |

信号：ETCH_TOP（L1，30 mm）与 ETCH_BOTTOM（L6，30 mm）；参考地：INNER1（L1 下方）与 INNER4（L6 上方）。

## 平面图元（layout JSON）

`projects/Diff_Via_Sim/pcb/diff_via_layout.json` 共 23 个图元：

- 板框 `board_outline` 60 × 6 mm；
- L1 / L6 各 2 条差分线（`trace_top_a/b`、`trace_bottom_a/b`），线宽由 100 Ω 目标反解；
- INNER1…INNER4 每个平面拆成 4 块（左、右、上、下），在过孔对周围留出长圆形避让（因为 3D Layout 不做布尔，必须在生成阶段把避让“物化”）；
- 2 个信号过孔 + 4 个伴随地孔（`via_sig_*`、`via_gnd_*`）。

## 关键参数

| 项 | 值 |
|---|---|
| 差分孔间距 pitch | 0.7569 mm（29.8 mil） |
| 钻孔 / 焊盘半径 | 0.127 / 0.2286 mm（5 / 9 mil） |
| 反焊盘半径 | 0.7239 mm（28.5 mil） |
| 线宽 w | **0.2562 mm**（基于 0.105 mm 介质、Dk 3.1、pitch 固定 → gap = 0.5007 mm） |
| 解析 Zdiff | 100.0 Ω（±10% 量级，未仿真验证） |

## 本次构建结果

- 设计：`projects/Diff_Via_Sim/pcb/diff_via_pcb.aedt`，Design `DiffViaPCB`（HFSS 3D Layout）
- 层叠：11 层全部按配置建立，总厚 1.600 mm，`signal_to_reference_height_mm = 0.105`
- 图元：14 个几何对象（板框/走线/平面/过孔）
- `ValidateFullDesign` → `True`
- 扫描：`Sweep_0to38G_401pt`（0–38 GHz，401 点，插值）

## 尚未完成（下一步）

1. **4 个端口**：3D Layout 里每条走线端头一个 edge port（P1a/P1b 在上层 x=0，P2a/P2b 在下层 x=60），共 4 个单端端口 → 4 端口 S 矩阵 → 后处理 Sdd11/Sdd21。仓库现有 `simads.hfss.ports` 只支持 2 端口滤波器口径，需要扩展或在 EDB 里直接创建 4 个 edge port。
2. 差分阻抗闭环：跑 TDR（10 ps）确认 100 Ω，必要时回改 `trace_w`。
3. 完整性：焊盘/反焊盘目前用平面避让 + 默认 padstack 表达，若要严格匹配 28.5 mil 反焊盘，需要在 padstack 里定义 anti-pad 或继续用平面拆分控制。
4. 旧的 3D Modeler 模型（`model/diff_via_channel.aedt` + `REVIEW_diff_via_channel.md`）保留作为几何对照，不再作为主模型。

## 进展记录

**2026-11-25 / 26**

- 修好 3D Layout 只建顶层图元的问题（`create_geometry` 原来只画 `layer in {cond, signal_layer}`）：现在 L6 走线与 INNER1–INNER4 平面全部按 JSON 层名创建，失败清单写入 `layout["_create_geometry_failures"]`。
- 端口结论（重要）：
  - **一条平面边只能给一个端口做参考**——第 2 个端口引用同一条边时 `AddRefPort` 必失败（此前"每隔一个失败"的假象就是这个原因）。
  - 改成每个端口用不同参考边后，4 个端口全部拿到参考（`ref_ok: true`），求解成功（1375 s），Touchstone 导出 401 点。
  - **但 S 参数仍是开路**（`S11≈0 dB`、`S31≈-25…-40 dB`）：因为参考边取在平面外缘（y=±3 mm），离走线太远，端口截面已经不是微带截面。
- 结论：参考边必须落在**走线正下方、同一 x 位置**。平面被反焊盘槽分成 4 块后，x=0 处只剩一条左边可用，两个端口抢同一条边，所以需要给每个端口准备独立的参考焊盘。

**下一轮计划（低成本迭代）**

1. 在 INNER1（x=0 附近）与 INNER4（x=60 附近）各加两块“参考焊盘”，与主平面重叠以保证同网连通，每块各有一条 x=0/x=60 的独立边；
2. 端口改为 circuit port + 参考焊盘边，先只解**单频 1 GHz**（1–2 分钟）验证 `S11≈-15 dB、S21≈-0.2 dB` 量级；
3. 量级对了再跑全扫（0–38 GHz、401 点），用 `plot_diff_via_pcb_sparams.py` 出 4 张 SVG + TDR。

## 复现

```powershell
$env:PYTHONPATH="D:\Work\SIM\ADS_AUTO_SIM\src"
D:\Microsoft\uv-venvs\ads-automation\Scripts\python.exe `
  tools\hfss\build_diff_via_pcb.py `
  --spec    projects\Diff_Via_Sim\model\diff_via_channel_spec.json `
  --stackup config\stackups\M9_6L_1P6MM.json `
  --project projects\Diff_Via_Sim\pcb\diff_via_pcb.aedt `
  --layout-out projects\Diff_Via_Sim\pcb\diff_via_layout.json `
  --out     projects\Diff_Via_Sim\pcb\build_result.json
```
