# 差分通道 90° 弯折方案（VIA_BEND_CORNER_PROPOSAL）

Status: Draft v0.1
Domain: VIA
Canonical: `docs/via/VIA_BEND_CORNER_PROPOSAL.md`
Related: `docs/via/VIA_LAYOUT_CODE_PROPOSAL.md`、`docs/dsp_sim/PARAM_MODELING.md` §12/§12.1、`docs/dsp_sim/PARAM_ATTEMPT_LOG.md` #14/#15、`src/simads/hfss/via_channel.py`
Last updated: 2026-12-13
Owner: DSP_SIM

> 这是"弯折（R93）"这个**方案**的文件。一个方案一个文件；不要把弯折方案塞进 PARAM_MODELING 的通用章节。

## 1. 目标与范围

让差分通道的走线支持**弯折**（转角），并且：

- 走线几何仍在代码里生成（遵守 `ARCH_LAYOUT_CODE_CONSTRAINT.md` 的 LAYOUT-CODE-01）；
- 端口在 HFSS 里建（可以是任意端口类型，按 `ARCH_LAYOUT_CODE_CONSTRAINT.md` 的口径）；
- 弯折后的通道能被求解、导出、按现有混合模口径打分。

**不在范围**：任意角度样条、圆弧半径扫描（先只做 90° 方角 + 45° 倒角两种）。

## 2. 现状与已证伪的两条路

| 尝试 | 做法 | 结果 | 证据 |
|---|---|---|---|
| A | 侧向 dogleg：两条线整体平移 `bend_mm`，过孔列用竖直 jog 接回 | **短路**：a/b 的 jog 落在同一 x 列且 y 区间重叠（a: −0.378→0.622，b: 0.378→1.378） | `PARAM_MODELING.md` §12 |
| B | 现成 `run_param_pair.py --segments "8:0,6:45,8:0"` | 能建能解（94.3 s），但导出 **SDD11 ≈ 0 dB、SDD21 −74 dB**（端口与走线没连上） | `rebuild/bend45/{run,score}.json` |

结论：弯折不是"把直线改成折线"这么简单——**转角处的走线方向改变 + 端口朝向 + 端口连接验证**三件事必须一起做。

## 3. 方案

### 3.1 几何（90° 转角）

```text
        ┌──────────────► +y（转弯后）
        │  b
   ─────┘              a、b 在转弯后沿 x 方向分开 ±pitch/2
   ┌─────┐
   │  a  │
   ▼     ▼
  +x 方向进入转角
```

- 两条线在转角前沿 +x，间距 = `Pitch`（在 y 方向分开）；
- 各自在**不同的 x** 处转向 +y，转弯后间距仍然是 `Pitch`（在 x 方向分开 ±Pitch/2）；
- 转角用**方角**（两段矩形相交）或 **45° 倒角**（三段矩形），二者都用多边形/矩形表达，不依赖 HFSS 建模；
- 两条线的长度差 = `Pitch`（等长约束需要额外蛇形补偿，本方案先如实报 skew ≈ 5 ps @Pitch=0.757 mm）。

### 3.2 参数

| 参数 | 含义 | 默认 |
|---|---|---|
| `bend.enabled` | 是否弯折 | false |
| `bend.angle_deg` | 转角角度（本方案只允许 90） | 90 |
| `bend.chamfer_mm` | 45° 倒角宽度（0 = 纯方角） | 0 |
| `bend.turn_after_mm` | 从走线起点到转角的长度 | 取 `L_top` |
| `bend.leg_mm` | 转弯后的直段长度 | 取 `L_bottom` |

### 3.3 端口（在 HFSS 里建，任选类型）

| 端口位置 | 建议类型 | 说明 |
|---|---|---|
| 近端（x=0，L1） | wave port（面朝 −x） | 现有差分波端口可直接用 |
| 远端（转弯后，L_bottom 末端） | wave port，面朝 +y（XZ 面） | **新技术点**：端口面朝向随走线方向改变 |

端口必须用 `ValidateCircuit` + 端口面 bbox 回读双重确认（B 方案的教训：能解 ≠ 端口接上了）。

### 3.4 实施步骤

1. 在 `via_channel` 的几何计划里加入 `bend` 段（走线拆成"直段 + 转角段 + 直段"）；
2. layout 生成器（见 `VIA_LAYOUT_CODE_PROPOSAL.md`）输出转角多边形；
3. 导入后建两类端口（近端 −x、远端 +y），跑 `ValidateCircuit`；
4. 求解 → 导出 → 按混合模口径打分（`score_channel_mixed_mode.py`）。

## 4. 验收判据

| # | 判据 | 阈值 |
|---|---|---|
| 1 | 两网络最小间距 | > 0（用几何自检，不允许接触） |
| 2 | `ValidateCircuit` | 通过 |
| 3 | 端口与走线连接 | 端口面 bbox 与走线端点重合（≤1 µm） |
| 4 | `SDD21` @10 GHz | ≥ −1 dB |
| 5 | `SCD21` | ≤ −22 dB |
| 6 | 与直连模型对比 | 弯折引起的 `ΔSDD21` ≤ 0.5 dB（同长度下） |
| 7 | 长度失配 | 如实报告 skew（ps），不隐藏 |

## 5. 风险与对策

| 风险 | 对策 |
|---|---|
| 90° 方角在 HFSS 里产生尖角场集中 | 提供 `chamfer_mm` 参数，默认 0，角点验证后再定 |
| 远端端口面朝 +y 时参考面选错 | 参考面取转弯后最近的 gnd 平面，并在 build manifest 记录 |
| 两条线长度差导致 SCD21 变差 | 先如实测量；若超阈值再加蛇形补偿（另立方案） |
| 与"版图代码化"冲突 | 几何只经 layout 生成器；HFSS 侧只建端口 |

## 6. 与其它文档的关系

- 约束：`ARCH_LAYOUT_CODE_CONSTRAINT.md`（LAYOUT-CODE-01）；
- 实施总方案：`VIA_LAYOUT_CODE_PROPOSAL.md`（本方案是它的一个子方案）；
- 失败记录：`PARAM_MODELING.md` §12/§12.1、`PARAM_ATTEMPT_LOG.md` #14/#15；
- 状态：`PARAM_MODELING.md` §12 的 R93 条目在本方案完成后改为 closed。
