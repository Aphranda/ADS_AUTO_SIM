# 差分通道端口方案（VIA_PORT_SCHEME_PROPOSAL）

Status: Draft v0.1
Domain: VIA
Canonical: `docs/via/VIA_PORT_SCHEME_PROPOSAL.md`
Related: `docs/via/VIA_LAYOUT_CODE_PROPOSAL.md`、`docs/via/VIA_PORT_ANALYSIS.md`、`docs/dsp_sim/PARAM_MODELING.md` §3/§11、`docs/arch/HFSS_LAYOUT_JSON_INTERFACE.md`
Last updated: 2026-12-13
Owner: DSP_SIM

> 这是"端口怎么建"这个**方案**的文件。端口属仿真设置（不受 LAYOUT-CODE-01 约束），
> 但**端口方案**会影响打分口径与结论，必须单独成方案并冻结。

## 1. 目标与范围

为差分过孔通道确定端口方案，使得：

- 能测到差分（SDD）与共模转换（SCD）两类指标；
- 能覆盖"DSP 差分 → 2×50 Ω 单端"的真实拓扑；
- 打分口径唯一、可复核（避免再次出现"混合模数据又做一次变换"）。

**不在范围**：连接器 launch 的 3D 细节（另见 `docs/diff_cpwg/*`）。

## 2. 候选方案

| 方案 | 端口构造 | 优点 | 缺点 | 现有证据 |
|---|---|---|---|---|
| **A. diff-diff** | 每端**一个波端口面覆盖两条线**，自动 2 个 terminal；builder 里声明差分对 | 简单；导出即 **Diff/Comm 混合模**；角点扫描/基线都用它 | 无法直接给单端回损 | 50 mm 基线 **PASS**：Zdiff 97.59 Ω、SDD11 −17.95 dB、SDD21 −0.99 dB、SCD21 −45.3 dB（`rebuild/baseline50/score.json`） |
| **B. diff-se** | 近端 1 个差分波端口，远端 **2 个 50 Ω 单端波端口** | 直接对应"DSP 差分 → 2×50 Ω"拓扑；能报单端 S11/Z0 | 端口数 3、打分需同时判差分与单端 | 已建成并验证几何：`rebuild/diff_se/build.json`（sheet_match 全 True，单端面 `Trace_w+2*Se_m`、互不重叠） |
| **C. 4×SE** | 两端各 2 个单端波端口（共 4 端口） | 通用；可后处理出任意混合模 | 需要人/脚本做混合模变换，**易错** | TX1 4 端口历史：`results/TX1_4p.s4p`；端口顺序坑（`1=W1_P 2=W2_P 3=W1_N 4=W2_N`）已记入 `OPEN_SOURCE_REFERENCES.md` §2.4 |

## 3. 关键教训（决定方案取舍）

1. **导出可能是混合模**：builder 声明差分对后，AEDT 导出的是 `Diff_port1/Comm_port1/...`，
   若再套一次 terminal→mixed 公式，会把好模型算成 −11 dB 回损（R92，`PARAM_MODELING.md` §11）。
   打分器已按端口名自动识别，但**方案上必须明确"哪种导出"**。
2. **端口顺序不能想当然**：`TX1_wave_40g.s4p` 的顺序是 `1=W1_P 2=W2_P 3=W1_N 4=W2_N`，
   S31 是插入损耗不是串扰（R71/R75）。
3. **能解 ≠ 接上了**：45° 折线方案导出 SDD11≈0 dB、SDD21 −74 dB，说明端口面与走线没连上。
   因此任何端口方案都必须有 `ValidateCircuit` + 端口 bbox 回读。

## 4. 建议（待确认）

| 场景 | 建议方案 | 理由 |
|---|---|---|
| 基线、角点表、参数扫描 | **A（diff-diff）** | 已 PASS、口径唯一、导出即混合模；扫描成本最低 |
| 需要单端指标（连接器/扇出） | **B（diff-se）** | 与真实拓扑一致；几何已验证 |
| 需要逐端口诊断 | C（4×SE）+ 显式配对 | 仅诊断用，不作为结论口径 |

**打分口径**：一律用 `tools/score_channel_mixed_mode.py`（自动识别混合模导出），
`--pairs` 对 A 用 `1,2;3,4`、对 B 用 `1,2;3;4`、对 C 用 `1,2;3,4` 并附端口头记录。

## 5. 实施步骤

1. 在 spec 的 `ports.scheme` 里冻结取值（`diff-diff` / `diff-se` / `se-se`），builder 与 layout 生成器都读同一字段；
2. W12 的评分按 scheme 自动选 `--pairs`（已实现）；
3. 在 manifest 里记录：scheme、端口头（`! Port[i] = ...`）、`ValidateCircuit` 结果；
4. 每个方案至少各出一个可引用结果（A 已有 50 mm 基线；B 需补一次求解）。

## 6. 验收判据

| # | 判据 |
|---|---|
| 1 | 三种 scheme 的端口头都能被 manifest 记录并可复核 |
| 2 | 同一 spec 下 A/B 两种方案的差分结果差 ≤1 dB（否则说明端口引入误差） |
| 3 | 打分器对三种 scheme 均无需人工改参数 |
| 4 | 任何"端口没接上"的情况必须被 `ValidateCircuit` 或 bbox 检查拦住 |

## 7. 与其它文档的关系

- 端口构造细节：`docs/via/VIA_PORT_ANALYSIS.md`（历史分析）、`OPEN_SOURCE_REFERENCES.md` §2.2/§2.4；
- 混合模口径：`PARAM_MODELING.md` §3、§11（R92 更正）；
- 版图侧：端口写在 layout JSON 的 `ports[]`（`HFSS_LAYOUT_JSON_INTERFACE.md`），HFSS 里创建。
