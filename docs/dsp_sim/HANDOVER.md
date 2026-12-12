# 交接单：DSP golden 模型求解（2026-12-12 收尾）

## 0. 一句话状态

**模型侧已经全部打通，卡在"cutout 模型求解"这一步**：端口合法（`ValidateCircuit=1`）、几何 1:1、过孔齐全；
但同样的环境里，**冒烟模型 108 s 能解完，cutout 模型却停在 `Solving design setup` 不动**。

## 1. 环境（务必先确认，否则一切白搭）

| 项 | 状态 / 做法 |
|---|---|
| 仓库 | **`D:\Work\ADS_AUTO_SIM`**（本次会话 cwd 原为 `E:\14.OVLWork\OVLINK_REVIEW`，务必改成 D，否则拔 E 盘就崩） |
| 源板卡 | `D:\Work\DSP\Data\800G_87803_1291434\800G_87803_1291434-24.1.aedb` |
| Python | `D:\Aphranda\Python\python.exe`，`$env:PYTHONPATH="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"` |
| AEDT | `$env:ANSYSEM_ROOT261="D:\Hardware\ANSYS\ANSYS Inc\v261\AnsysEM"` |
| 许可 | 绑定 **WLAN MAC `B0DCEFB89F6E`**（曾绑蓝牙/以太网，两者都断开 → AEDT 静默卡死） |
| 已知坑 | pyaedt 1.10 在"设计无变量"时会抛 `'nonetype' object is not iterable on _get_var_list_from_aedt` |

## 2. 已经做完的（都有证据）

| 项 | 证据 |
|---|---|
| 8 条 DSP 出线 1:1 几何（46 图元，零失败） | `golden/run/TX*_golden_layout.aedt`；`runs/lane_goldens.json` |
| 全板 1:1 拷贝（908 多边形，面积 ≤0.019%） | `layout/board_copy_layout.json`；`runs/layout_constraints_board.json` |
| 裁切模型（1252 → 24 图元） | `golden/run/cutout/TX1.aedb` |
| **EDB 建端口（带参考面）→ 校验通过** | `ValidateCircuit=1`、`errors=0`；`tools/workflows/edb_ports_make.py` |
| 精简层（仅 TOP + L3_GND + L4_ART） | `golden/run/cutout/TX1_2L.aedb`（层删除成功，vias 462→待确认） |
| 冒烟门通过（环境正常时） | `runs/smoke.json`（solve 108.1 s） |
| 工作流 W11（cutout→ports→validate→solve→export） | `tools/workflows/golden_solve.py`；`config/workflows.json` |

## 3. 卡点与下一步（按顺序做）

1. **先跑 `TX1_2L.aedb`**（只有 3 层、带过孔）：打开 → `ValidateCircuit()` → 低频 1 GHz/2 点求解；
2. 若仍停 → 逐个减：先删 350 个地缝合孔（保留 4 个信号过孔），再删多余 GND 多边形；
3. 若冒烟也停 → 是环境/许可（查 WLAN MAC 绑定 + 重启许可服务 + 重启机器）。

失败判据：`ansysedt` CPU 长时间 < 10 s 且无 s4p → 停滞（不是慢）。
成功判据：`results/golden_TX1.s4p` 存在且字节 > 0，然后 `tools/score_diff_cpwg_skrf.py` 提 Zdiff。

## 4. 关键文件索引

| 用途 | 路径 |
|---|---|
| 求解脚本（带变量 workaround） | `runs_solve_with_var.py` |
| 打点脚本 | `runs_probe_step.py` |
| 层精简脚本 | `tools/layout/reduce_layers.py` |
| 端口生成（EDB） | `tools/layout/copy_board_geometry.py`、`tools/workflows/edb_ports_make.py` |
| 模型图（信号+参考+过孔） | `layout/cutout_TX1_both.svg` |
| 报告（本目标 20 轮） | `docs/dsp_sim/ROUND_*_SOLVE_REPORT.md` |

## 5. 新会话第一件事

```powershell
cd D:\Work\ADS_AUTO_SIM
$env:PYTHONPATH="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"
$env:ANSYSEM_ROOT261="D:\Hardware\ANSYS\ANSYS Inc\v261\AnsysEM"
& D:\Aphranda\Python\python.exe -u runs_solve_with_var.py   # 先试原模型
# 再把 runs_solve_with_var.py 里的 PROJ 改成 ...\cutout\TX1_2L.aedb
```

## 6. 残余编号（与 ROUND 报告一致）

| ID | 内容 | 状态 | 复验判据 |
|---|---|---|---|
| R72 | AEDT 会话/许可卡死 | **关闭**（重启 + 许可改绑 WLAN 后冒烟 108 s PASS） | 
uns/smoke.json verdict=PASS |
| **R73** | cutout 模型求解停滞（非环境） | OPEN | 
esults/golden_TX1.s4p 字节 > 0 |
| R71 | 裁切模型求解出数 | OPEN（依赖 R73） | 同上 |
| R70 | 整层导出缺过孔 | **关闭** | cutout_TX1_both_layout.json 含 354 vias |
| R30 | Zdiff 与参数化模型校准 | OPEN | score.json 中 Zdiff 与 95 Ω 对照 |

> 交接原则：**每一轮以证据（ValidateCircuit 输出 / s4p / Zdiff）收口**，
> 不把 nalyze=True 当作成功；停滞判据是 nsysedt CPU 长期 < 10 s 且无 s4p。
