# 工具登记表（Tool Registry）

Status: Active v0.1
Domain: TOOLS
Canonical: `docs/TOOL_REGISTRY.md`
Related: `docs/diff_cpwg/03_M1_ENV_GATE.md`、`tools/hfss/smoke_hfss3dlayout.py`
Last updated: 2026-12-11

> 只登记**会改变结论**的工具版本：求解器、驱动库、转换器。
> “能跑”不是事实，“在哪个版本组合上能跑”才是事实。

## 1. 当前机器（DSP_SIM / 800G 项目）

| 工具 | 版本 | 路径 | 状态 | 负责 |
|---|---|---|---|---|
| AEDT / HFSS | 2026.1（v261） | `D:\Hardware\ANSYS\ANSYS Inc\v261\AnsysEM\ansysedt.exe` | 已验证：非图形启动、3D Layout 建模、求解 | — |
| Cadence SPB + Extracta | SPB 24.1（extracta 24.1-S008） | `D:\Hardware\Cadence\SPB_24.1\tools\bin` | 已验证：`.brd → .aedb`；**必须在 PATH 上** | — |
| Python | 3.11.9 | `D:\Aphranda\Python\python.exe` | 已验证 | — |
| pyaedt / ansys-aedt-core | **1.10.0** | `<repo>\.deps` | ⚠️ 部分验证：见 §2 | — |
| scikit-rf | 2.3.0 | `<repo>\.deps` | 已验证：mixed-mode + TDR | — |
| PyYAML / psutil / numpy | 6.0.4 / 7.2.2 / 2.4.6 | `<repo>\.deps` | 已验证（pyaedt 依赖） | — |

运行环境固定为：

```powershell
$env:PYTHONPATH = "<repo>\.deps"
$env:ANSYSEM_ROOT261 = "D:\Hardware\ANSYS\ANSYS Inc\v261\AnsysEM"
```

## 2. pyaedt 版本矩阵（本次真实验证结果）

| pyaedt | 认 2026.1 | `Hfss3dLayout.stackup` | `modeler.create_edge_port` | 结论 |
|---|---|---|---|---|
| 1.3.0（仓库原配套） | ❌ `AEDT is not installed` | 有 | 有 | 与 2026.1 不兼容 |
| 1.6.0 | ✅ | 无 | 无（仅 `app.create_edge_port`） | 仓库封装不兼容 |
| **1.10.0** | ✅ | 无（用 `app.modeler.layers`） | 无（用 `app.create_edge_port`） | **当前采用，需按 §3 调用** |

## 3. 1.10.0 上已验证/未验证的调用

| 用途 | 调用 | 状态 |
|---|---|---|
| 叠层 | `simads.hfss.stackup.reset_stackup_from_config(app, cfg)`（`app.modeler.layers` 与 `app.modeler.stackup` 是同一对象） | ✅ 新建工程；重建时先确认层被清空 |
| 画铜 | `app.modeler.create_rectangle(layer, origin, size, name=, net=)` | ✅ |
| 端口 | `app.create_edge_port(assignment=trace, edge_number=n, is_wave_port=True)`；返回值不可靠（成功返回对象、失败返回 False），必须比较 `app.port_list` 前后差分 | ✅ |
| setup | `app.create_setup("S20")` + `props["Frequency"]` | ✅ |
| sweep | `app.create_linear_count_sweep(setup=, unit="GHz", ...)`（参数名是 `unit` 不是 `units`） | ✅ |
| 求解 | `app.analyze("S20")` | ✅（3–30 s，50 mm / 20 GHz / 41 点） |
| 导出 | `app.export_touchstone(setup=, sweep=, output_file=)` | ✅ 2 端口小模型通过；⚠️ 4 端口 50 mm 模型报 `ExportNetworkData`（见 03_M1 F7） |

## 4. 规则

1. **换版本先跑冒烟测试**：`python tools/hfss/smoke_hfss3dlayout.py`，2 分钟出红/绿；红则不得进入建模。
2. **不允许裸 `Hfss3dLayout(...)`**：统一走 `simads.hfss.session.open_hfss3dlayout_session`（含锁、reaper、超时）。
3. 任何新版本组合的验证结果**追加**到 §2/§3，不覆盖历史行。
4. 本表与 `projects/*/runs/*.json` 里的 `tool` 字段必须一致。
## 5. 工作副本与网络（2026-12-11）

| 项 | 值 | 说明 |
|---|---|---|
| 工作副本 | `D:\Work\ADS_AUTO_SIM` | 从 E 盘（移动硬盘，易掉盘）迁出后的主工作目录 |
| 依赖 | `D:\Work\ADS_AUTO_SIM\.deps` | pyaedt 1.10.0 / scikit-rf 2.3.0 / numpy 1.26.4；`PYTHONPATH` 指向此处 |
| 源副本 | `E:\14.OVLWork\OVLINK_REVIEW\ADS_AUTO_SIM` | 只读备份；E 盘掉盘会导致 `FileNotFoundError: 'E:\\'` |
| GitHub 访问 | 需要走本机代理 `http://127.0.0.1:7890` | 直连会 `Recv failure: Connection was reset`；用法见下 |

```powershell
# 推送（Windows 用户代理已启用 127.0.0.1:7890，但 git 不会自动继承）
git -c http.proxy=http://127.0.0.1:7890 push origin main
# 或一次性固定
git config --global http.proxy http://127.0.0.1:7890
```