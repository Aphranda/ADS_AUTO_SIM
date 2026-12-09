# 契约、工件与门禁

Status: Draft v0.1
Domain: SIM
Canonical: `docs/02_CONTRACTS_AND_GATES.md`
Related: `docs/00_DESIGN_PROPOSAL.md`, `docs/01_STACKUP_GEOMETRY_SIMSETUP.md`
Last updated: 2026-12-08

---

## 1. 契约登记

只登记**跨边界、稳定、可验证**的承诺。失效改 `superseded`，不物理删除。

| ID | 承诺（一句话） | 版本 | 正文位置 | 检查 | 状态 |
|---|---|---|---|---|---|
| DCP-01 | 叠层为 4 层 RO4003C，模型只含 L1/L2，L2 为完整地 | 1 | `docs/01` §1 | `audit_geometry.py` 叠层组 | active |
| DCP-02 | 差分段 100 Ω、单端段 50 Ω，线宽由 `cpwg_synth.py` 反解、由 HFSS TDR 闭环 | 1 | `docs/00` §4 | `score.json` 的 `z_*` 字段 | pending（待 M3） |
| DCP-03 | 分叉段线宽从 `w_diff` 连续锥到 `w50`，锥形与分叉同长 | 1 | `docs/01` §3.3 | `audit_geometry.py` 锥形组 | active |
| DCP-04 | 端口为 1 差分 + 2 同轴，差分对 `DIFF_P1` 参考 100 Ω | 1 | `docs/01` §4 | `ports.json` 端口数与命名 | active |
| DCP-05 | 任何结论必须关联 run 编号、参数快照、s4p 与复核人 | 1 | 本文件 §2、§4 | `receipt.json` 完整性检查 | active |
| DCP-06 | 候选与基线必须同一套求解设置，否则不得对比 | 1 | 本文件 §5 | `run.json` 的 setup 指纹 | active |
| DCP-07 | 待定项（连接器尺寸、pitch、频段）不得进入判据，只作候选变量 | 1 | `docs/00` §3.2 | 评审 | active |

---

## 2. 五件工件

### 2.1 candidate.json

```json
{
  "schema_version": "0.1.0",
  "candidate_id": "v0_baseline",
  "stackup_id": "RO4003C_4L_L1L2",
  "derived_from": null,
  "created_at": "2026-12-08T22:30:00+08:00",
  "generator": {"script": "tools/hfss/cpwg_synth.py", "version": "0.1.0"},
  "params": {"w_diff": 0.613, "s_diff": 0.2, "g_diff": 0.25, "w50": 0.976,
             "g50": 0.25, "l_diff": 20.0, "l_taper": 8.0, "l_se": 5.0,
             "p": 10.0, "pad_d": 1.2, "antipad_d": 3.2, "via_ring_r": 2.6,
             "n_vias": 8, "via_d": 0.3},
  "notes": "解析初值，未仿真"
}
```

### 2.2 run.json

```json
{
  "schema_version": "0.1.0",
  "run_id": "run_20261208_2230_v0",
  "candidate_id": "v0_baseline",
  "tool": {"name": "ansysedt", "version": "2026.1", "driver": "pyaedt 1.3.0"},
  "setup": {"solution": "DrivenTerminal", "f_start_ghz": 0.1, "f_stop_ghz": 20.0,
            "sweep": "Interpolating", "points": 200, "max_delta_s": 0.02,
            "passes": {"min": 2, "max": 12}},
  "setup_fingerprint": "sha256:...",
  "started_at": "...", "finished_at": "...", "wall_s": 0,
  "status": "ok|failed|timeout",
  "exit_code": 0,
  "log_path": "runs/run_.../aedt.log",
  "artifacts": ["results/v0_baseline/design.s4p"]
}
```

### 2.3 state.json

```json
{
  "schema_version": "0.1.0",
  "current_stage": "baseline|sweep|closed",
  "last_run_id": "run_20261208_2230_v0",
  "gates": {"G0": "pass", "G1": "pending", "G2": "pending", "G3": "pending",
            "G4": "pending", "G5": "pending", "G6": "pending"},
  "resumable": true,
  "blocked_by": []
}
```

### 2.4 score.json

```json
{
  "schema_version": "0.1.0",
  "score_profile_id": "diff_cpwg_launch_v1",
  "candidate_id": "v0_baseline",
  "metrics": {
    "zdiff_mean_ohm": 0.0, "zdiff_min_ohm": 0.0, "zdiff_max_ohm": 0.0,
    "sdd11_worst_db": 0.0, "sdd11_worst_ghz": 0.0,
    "sdd21_min_db": 0.0, "se_s11_worst_db": 0.0,
    "scd21_worst_db": 0.0, "skew_ps": 0.0
  },
  "gates": {"G3": "pass|fail", "G4": "pass|fail", "G5": "pass|fail"},
  "verdict": "PASS|FAIL|PENDING_REVIEW",
  "notes": ""
}
```

### 2.5 receipt.json

```json
{
  "schema_version": "0.1.0",
  "candidate_id": "v0_baseline",
  "run_id": "run_20261208_2230_v0",
  "files": [{"path": "results/v0_baseline/design.s4p", "sha256": "..."}],
  "reviewer": "独立复核人",
  "reviewed_at": "...",
  "verdict": "APPROVE|APPROVE_WITH_NOTES|REJECT",
  "must_fix": []
}
```

---

## 3. 命名与目录

```
projects/diff_cpwg_tlf50/
  layout/
    v001/                       # 当前基线版图
      diff_cpwg_tlf50_v001_layout.json
      diff_cpwg_tlf50_v001_layout.svg
    v002/                       # 后续迭代版本，JSON 与同名 SVG 配对
  baseline/                     # 基线 AEDT 工程与导出
  candidates/<candidate_id>/    # candidate.json，关联 layout 中的版图
  runs/<run_id>/                # run.json + aedt.log + 原始输出
  results/<candidate_id>/       # s4p、score.json、TDR/S 参数 CSV
  evidence/<candidate_id>/      # receipt.json、对比图、复核记录
  state.json
```

规则：

- 版图按 `layout/vNNN/` 归档，每版 JSON 与 SVG 使用相同文件名主干。SVG 从对应 JSON 的几何和端口生成。
- 生成下一版时，通过生成器的 `--out` 指定新版本路径，例如 `projects/diff_cpwg_tlf50/layout/v002/diff_cpwg_tlf50_v002_layout.json`，同时输出同名 SVG。
- `run_id` 格式 `run_YYYYMMDD_HHMM_<candidate_id>`，全局唯一。
- 同一候选重跑不覆盖，新建 run_id；质量差的 run 保留并在 `run.json.status` 注明。
- 任何手工改的几何必须回写 `candidate.json`，不允许"模型里改了、JSON 没改"。

---

## 4. 门禁

| 门 | 判据 | 证据 | 不通过 |
|---|---|---|---|
| G0 环境与基线 | AEDT 非图形启动成功；二层 vs 四层 A/B：|ΔS11| ≤ 1 dB、|ΔS21| ≤ 0.2 dB；连接器模型尺度正确（内导体 φ1.25 mm ± 0.02） | `runs/G0_*`、`ab_2l_4l.json` | 停 |
| G1 几何/材料 | 审计 0 error；尺寸与 `candidate.json` 一致；叠层与 stackup 配置一致 | `audit.json` | 停 |
| G2 数值质量 | §01.6 的 5 条全过 | `convergence.csv` | 加密网格重跑 |
| G3 阻抗 | 差分段 TDR 100 ± 10 Ω；launch 局部 ≥ 85 Ω；单端 50 ± 5 Ω | `tdr.csv`、`score.json` | 进候选 |
| G4 传输/回波 | SDD11 ≤ −15 dB、SDD21 ≥ −1.5 dB @20 GHz、单端 S11 ≤ −15 dB | `score.json` | 进候选 |
| G5 模式转换/偏斜 | SCD21 ≤ −25 dB、偏斜 ≤ 1 ps | `score.json` | 进候选 |
| G6 证据 | 五工件齐全、哈希可复算、独立复核签字 | `receipt.json` | 不得标 PASS |

判据口径：

- 回损/插损取 0.1–20 GHz 全带最差值（worst-case），不取平均。
- TDR 阻抗在差分段中段取 20 mm 窗口的均值 ± 波动；launch 处取焊盘中心 ±1 mm 窗口的最小值。
- 偏斜由两条单端路径的群时延差求得，取 1–20 GHz 的均值。

---

## 5. 执行约定（失败、超时、续跑）

| 项 | 约定 |
|---|---|
| 启动 | `ansysedt.exe -ng -batchsolve <project>` 或 pyaedt `Desktop(non_graphical=True)` |
| 超时 | 单次求解 4 h；超时写 `status: "timeout"`，不重试同一参数 |
| 重试 | 仅对"启动失败/许可证冲突"重试 1 次；数值不收敛不算失败，按 G2 处理 |
| 锁文件 | 启动前检测 `ansysedt.exe` 进程；存在 `*.aedt.lock` 且无进程时清理 |
| 并发 | 单机同时只跑 1 个 AEDT 实例（许可证与内存） |
| 退出码 | 0 成功；2 参数/契约错误；3 求解失败；4 收敛/数值门未过；5 证据不全 |

---

## 6. 复核

独立复核人只做三件事：

1. 用 `receipt.json` 里的哈希复算文件是否存在、是否被改。
2. 重跑 `tools/score/score_diff_cpwg.py`，看 `score.json` 是否一致。
3. 抽查一张 TDR 和一张 SDD21，确认曲线与结论方向一致。

复核结论写进 `receipt.json`，不写进 `score.json`——**生成与验收分离**。
