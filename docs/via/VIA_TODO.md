# VIA 待办

Status: Active
Domain: VIA
Canonical: `docs/via/VIA_TODO.md`
Related: `docs/via/VIA_ARCHITECTURE.md`, `docs/via/VIA_TASK_PROGRESS.md`
Last updated: 2026-11-29

## 文档接口与状态规则

- 本文件是**唯一**的状态事实源；其它文档不得自称"当前进度"。
- 状态枚举：`TODO` / `DOING` / `DONE` / `BLOCKED` / `SUPERSEDED`。
- 完成必须有证据条目（`VIA_TASK_PROGRESS.md` 的 ID + 路径），否则只能算 DOING。

## 已有基线

| 项 | 状态 |
|---|---|
| M9 六层 1.6 mm 层叠 | DONE |
| 参数化 3D Layout 生成（spec → layout → 工程） | DONE |
| 40 项几何自检 | DONE（0 error / 0 warning） |
| 逐层 SVG + A/B 对比图 | DONE |
| 4 个 GCPW 端口建立 | DONE |
| 端口正确性（S 参数可用） | **BLOCKED** |
| GCPW 100 Ω（TDR 验证） | TODO |

## 当前主线

把端口跑通并给出可信的 4 条 S 参数曲线（Sdd11 / Sdd21 / Scc11 / Scd21），
然后回到"100 Ω 是否成立"这个问题上做 TDR 标定。

## 里程碑总览

| 里程碑 | 内容 | 退出门禁 |
|---|---|---|
| M1 | 几何闭环 | 40 项审计全过 + A/B 图可读 |
| M2 | 端口闭环 | 4 端口 S 参数物理合理（S11 < −10 dB，S21 > −4 dB @19 GHz） |
| M3 | 阻抗闭环 | TDR 落在 100 ± 8 Ω，线宽/反焊盘定稿 |
| M4 | 收口 | 四张 SVG 曲线 + 终版工程 + 证据索引 |

## 分阶段任务

| ID | 任务 | 状态 | 完成或退出门禁 |
|---|---|---|---|
| VIA-T01 | 层叠与图元参数化 | DONE | `audit.json` 40/40 |
| VIA-T02 | 反焊盘按讲义口径（长圆槽） | DONE | 轮廓偏差 0.000 µm |
| VIA-T03 | 信号层挖空（cpw/uniform 两版） | DONE | I2/I3 通过，A/B 图 |
| VIA-T04 | 地孔规范化（回流孔 + 缝合孔） | DONE | J1–J4、K1 通过 |
| VIA-T05 | 4 个 GCPW 端口 | DONE | `ports_edges.json` 4/4 挂参考 |
| VIA-T06 | 端口正确性判定 | BLOCKED | S11 < −10 dB 且 S21 > −4 dB |
| VIA-T07 | 收敛重跑（6 pass / ΔS 0.02 / 101 点） | TODO | 结果与 T06 门禁对比 |
| VIA-T08 | 端口类型改 Wave（若 T07 仍开路） | TODO | T06 门禁通过 |
| VIA-T09 | TDR 标定线宽/反焊盘 | TODO | Zdiff 100 ± 8 Ω |
| VIA-T10 | 四张 S 参数 SVG | TODO | Sdd11/Sdd21/Scc11/Scd21 |
| VIA-T11 | A/B 两版定量对比（同端口比 TDR） | TODO | 结论写入 GEOMETRY_ANALYSIS |

## 当前阻塞

**VIA-T06 阻塞于"结果不可信"而非"几何错误"**：
上次求解只跑 2 次自适应（ΔS 0.08），且 S11 ≈ 0 dB / S31 < −70 dB，
无法区分是端口错还是网格未收敛。解除方式见 T07 → T08 的顺序。

## 完成定义

- 每个 DONE 都能在 `VIA_TASK_PROGRESS.md` 找到 PASS 证据；
- M2/M3 的门禁由 s4p 数值判定，不接受"看起来对"；
- 失败的尝试保留原始错误与回退路径，不得用最终通过覆盖。
