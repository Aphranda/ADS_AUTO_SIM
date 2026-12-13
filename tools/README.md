# tools/ 目录说明（自动生成）

Status: Active
Domain: TOOLS
Canonical: `tools/README.md`
Related: `docs/arch/PYTHON_SCRIPT_MANAGEMENT.md`、`tools/script_registry.json`、`docs/WORKFLOWS.md`
Last updated: 2026-12-13
Owner: DSP_SIM

> 由 `tools/workflows/build_tools_index.py` 生成，**勿手改**。
> 规则：**根目录只放跨域 CLI**；按领域的能力放子目录；退役脚本进 `tools/attic/`
> （`production_allowed=false`，只读留档）。

## 1. 子目录职责

| 目录 | 放什么 | 例子 |
|---|---|---|
| `tools/hfss/` | HFSS/AEDT：建模、求解、导出、端口、探针 | `build_diff_via_channel.py`、`solve_param_channel.py` |
| `tools/layout/` | 版图生成与校验（layout JSON / DXF / SVG） | `generate_*_layout.py`、`check_layout_contract.py` |
| `tools/extract/` | 从板卡/EDB/JSON 提取参数 | `extract_lane_params.py`、`trace_centerline.py` |
| `tools/workflows/` | 工作流入口与门禁（W0–W15） | `check_all.py`、`run_param_channel.py` |
| `tools/contracts/` | 输入契约检查 | `check_contracts.py` |
| `tools/reports/` | 报告资产 | `build_report_manifest.py` |
| `tools/ads/` | ADS 侧脚本（运行时 ads） | `ads_import_dxf_add_ports.py` |
| `tools/attic/` | **退役**：一次性/项目专用脚本，只读留档 | `freeze_i7_fr4_baselines.py` |

## 2. 根目录脚本（70 个）

| 脚本 | 分类 | 已登记 | 说明（docstring 首行） |
|---|---|---|---|
| `ads_clone_emsetup_template.py` | production | ✅ | Compatibility wrapper for tools/ads/ads_clone_emsetup_template.py. |
| `ads_import_dxf_add_ports.py` | production | ✅ | Compatibility wrapper for tools/ads/ads_import_dxf_add_ports.py. |
| `ads_probe_ael_words.py` | production | ✅ | Probe AEL words inside an ADS Python context. |
| `ads_profiles.py` | production | ✅ | Compatibility wrapper for ADS installation/workspace profiles. |
| `ads_run_rfpro_fem.py` | production | ✅ | Compatibility wrapper for tools/ads/ads_run_rfpro_fem.py. |
| `ads_sync_stackup.py` | production | ✅ | Synchronize stackup-derived ADS technology files into a workspace library. |
| `analyze_ads_dataset.py` | production | ✅ | Inspect or score ADS dataset files produced by FEM/RFPro simulations. |
| `analyze_connector_s2p.py` | production | ✅ | Score Touchstone S2P files for SMA connector launch simulations. |
| `analyze_diff_cpwg_baselines.py` | production | ✅ | Compare uniform CPWG coupons and the original V7 transition sweeps. |
| `analyze_filter_s2p.py` | production | ✅ | Score ADS/Touchstone S2P files for the 6-8 GHz SIM-83+ output filter. |
| `analyze_sparams.py` | production | ✅ | Unified config-backed S-parameter scoring CLI. |
| `analyze_two_line.py` | production | ✅ | Two-line extraction: separate line attenuation from launch loss. |
| `audit_json_artifacts.py` | diagnostic | ✅ | Audit tracked JSON/JSONL artifacts against SIM naming rules. |
| `build_i7_fr4_optimization_dataset.py` | production | ✅ | Build a joined optimization dataset for the FR4 7th-order interdigital BPF. |
| `build_interdigital_nn_dataset.py` | production | ✅ | Build a refined-parameter NN dataset for the FR4 7th-order interdigital BPF. |
| `build_pixel_qr_nn_dataset.py` | production | ✅ | Build a neural-network dataset for pixel QR BPF S-parameter candidates. |
| `check_ads_profile.py` | diagnostic | ✅ | Validate configured ADS automation profiles without launching FEM. |
| `check_ads_python_env.py` | diagnostic | ✅ | Check whether the current Python can import Keysight ADS automation APIs. |
| `check_editable_install.py` | diagnostic | ✅ | Check whether the SIM ADS automation package is installed editably. |
| `check_layout_contract.py` | diagnostic | ✅ | Validate generated layout JSON files against a standard pipeline contract. |
| `check_machine_profile.py` | diagnostic | ✅ | Check SIMADS machine, ADS, and HFSS profile auto-detection. |
| `check_pipeline_contract.py` | diagnostic | ✅ | Validate a standard ADS automation pipeline contract without running ADS/FEM. |
| `check_round_script_migration.py` | diagnostic | ✅ | Validate the round script migration index. |
| `compare_ads_hfss_sparams.py` | production | ✅ | Compare ADS and HFSS S-parameter traces. |
| `compare_power_sum.py` | production | ✅ | Compare power sums (|Sdd21|^2+|Sdd11|^2) at fixed frequencies for several s4p. |
| `deembed_launch.py` | production | ✅ | Extract the pin-port launch reactance and de-embed it from short lines. |
| `export_ads_fem_dataset.py` | production | ✅ | Compatibility wrapper for tools/ads/export_ads_fem_dataset.py. |
| `generate_filter_sweep.py` | production | ✅ | Generate a batch of interdigital filter DXF candidates from a CSV plan. |
| `generate_folded_sir_bpf_layout.py` | production | ✅ | Compatibility wrapper for tools/layout/generate_folded_sir_bpf_layout.py. |
| `generate_hilo_sir_bpf_layout.py` | production | ✅ | Compatibility wrapper for tools/layout/generate_hilo_sir_bpf_layout.py. |
| `generate_interdigital_filter_layout.py` | production | ✅ | Compatibility wrapper for tools/layout/generate_interdigital_filter_layout.py. |
| `generate_paper_mixed_sir_bpf_layout.py` | production | ✅ | Compatibility wrapper for tools/layout/generate_paper_mixed_sir_bpf_layout.py. |
| `generate_pixel_qr_bpf_layout.py` | production | ✅ | Compatibility wrapper for tools/layout/generate_pixel_qr_bpf_layout.py. |
| `generate_stub_bpf_layout.py` | production | ✅ | Compatibility wrapper for tools/layout/generate_stub_bpf_layout.py. |
| `loss_budget.py` | production | ✅ | Analytical loss budget for the CPWG baseline (+ optional comparison to an s4p). |
| `make_next_filter_candidates.py` | maintenance | ✅ | Create the next heuristic ADS filter optimization plan. |
| `make_tx_band_mcfil_cnn_iteration.py` | maintenance | ✅ | Train a small TX_BAND1 MCFIL CNN ranker and emit next HFSS candidates. |
| `patch_ads_substrate_pcvia.py` | maintenance | ✅ | Patch an ADS substrate XML file with a pcvia1 via layer definition. |
| `plot_channel_svg.py` | diagnostic | ✅ | Two-panel SVG of a built HFSS channel from its build.json solids. |
| `plot_connector_before_after_svg.py` | diagnostic | ✅ | Plot a before/after overlay for connector launch S-parameter traces. |
| `plot_connector_s_curves_svg.py` | diagnostic | ✅ | Plot connector launch S-parameter curves as SVG files. |
| `plot_connector_smith_svg.py` | diagnostic | ✅ | Plot Smith chart SVGs for connector launch S2P files. |
| `plot_connector_tdr_svg.py` | diagnostic | ✅ | Generate band-limited connector TDR CSV and SVG from an S2P file. |
| `plot_corner_table_svg.py` | diagnostic | ✅ | Corner-table SVG from runs/param_channel_sweep.json (one group per metric). |
| `plot_diff_cpwg_results.py` | diagnostic | ✅ | Plot straight/taper CPWG comparisons from 50-ohm S4P exports. |
| `plot_filter_s_curves_svg.py` | diagnostic | ✅ | Plot RFPro S-parameter curves as SVG files. |
| `plot_layout_svg.py` | diagnostic | ✅ | Plan view (top-down) SVG of chosen layers of an EDB: signal + reference. |
| `plot_param_heatmap_svg.py` | diagnostic | ✅ | Heatmap SVG of a parametric grid: Zdiff(w, s) from runs_param_grid.py output. |
| `plot_sdd_svg.py` | diagnostic | ✅ | Plot differential S-parameters and differential input impedance to SVG. |
| `plot_sp8t_sparams_svg.py` | diagnostic | ✅ | Plot SP8T four-port through, return, and isolation traces as SVG. |
| `plot_stackup_svg.py` | diagnostic | ✅ | Draw a stackup cross-section SVG, top layer at the top, true thickness scale. |
| `plot_stub_compare_svg.py` | diagnostic | ✅ | SDD21 / SCD21 comparison for two mixed-mode channel exports (stub study). |
| `propose_filter_candidates.py` | production | ✅ | Unified candidate proposal entry point. |
| `propose_i7_fr4_surrogate_candidates.py` | production | ✅ | Propose FR4 7th-order interdigital candidates with a trust-region surrogate. |
| `rank_interdigital_surrogate_candidates.py` | production | ✅ | Rank interdigital candidate plans with a refined-parameter NN surrogate. |
| `rank_pixel_qr_surrogate_candidates.py` | production | ✅ | Rank pixel QR candidate masks with a trained S21 surrogate checkpoint. |
| `rebuild_backend_summary.py` | production | ✅ | Rebuild a backend-neutral run summary from run manifests. |
| `rebuild_sweep_summary.py` | production | ✅ | Rebuild a sweep summary from per-candidate score CSV files. |
| `run_ads_filter_candidate.py` | production | ✅ | Run the ADS automation flow for one interdigital filter candidate. |
| `run_ads_filter_sweep.py` | production | ✅ | Run the generated ADS/FEM closed loop for a CSV sweep plan. |
| `run_ads_filter_sweep_parallel.py` | production | ✅ | Run ADS/RFPro filter candidates concurrently in one ADS workspace. |
| `run_sim_filter_candidate.py` | production | ✅ | Standard single-candidate simulator entrypoint for ADS and HFSS backends. |
| `run_tx_band_mcfil_boardband_batch.py` | production | ✅ | Run TX_BAND1 MCFIL boardband candidates while reusing one AEDT session. |
| `run_tx_band_mcfil_boardband_candidate.py` | production | ✅ | Run one TX_BAND1 MCFIL HFSS boardband candidate and append TX feedback. |
| `score_channel_mixed_mode.py` | production | ✅ | Mixed-mode scoring for the parametric via channel (terminal S-parameter data). |
| `score_diff_cpwg.py` | production | ✅ | Score a diff-CPWG candidate from its Touchstone file. |
| `score_diff_cpwg_skrf.py` | production | ✅ | Score a differential CPWG result with scikit-rf (mixed mode + TDR + gates). |
| `score_tx_band_filter.py` | production | ✅ | Score TX_BAND1 filter HFSS trace CSV feedback. |
| `train_interdigital_surrogate.py` | production | ✅ | Train the refined-parameter interdigital S-parameter surrogate. |
| `train_pixel_qr_surrogate.py` | production | ✅ | Train a small CNN surrogate for pixel QR S-parameter prediction. |

## 3. 统计

| 项 | 值 |
|---|---|
| 全仓脚本 | 284 |
| 根目录 | 70 |
| 子目录 | 157 |
| attic（退役） | 57 |
| 登记表 | `tools/script_registry.json` |

## 4. 新增脚本怎么放

1. 先判断能否扩展已有模块（`src/simads/**`）——能就不新建脚本；
2. 新建则选子目录（按领域）；根目录只接受**跨域 CLI**；
3. 在 `tools/script_registry.json` 登记（`class` 必填），否则 W14 脚本登记门 FAIL；
4. 要进工作流则在 `config/workflows.json` 加条目，W15 检查字段/入口/产物/门禁自洽；
5. 退役脚本 `git mv` 进 `tools/attic/`，登记表标 `maintenance` + `production_allowed=false`。
