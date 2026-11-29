# VIA 许可证处置手册

Status: Active
Domain: VIA
Canonical: `docs/via/VIA_LICENSE_PLAYBOOK.md`
Related: `tools/env/README_ansys_license.md`, `docs/via/VIA_ARCHITECTURE.md`
Last updated: 2026-11-29

AEDT 起不来、卡十几分钟、PyAEDT 报 `'NoneType' object has no attribute 'GetName'`，
九成是许可证没起来；绝大多数情况是 **1055 端口被 NI 服务占用**。

## 症状 → 根因

| 症状 | 根因 |
|---|---|
| `ansysedt` 启动后长时间无响应，最后抛 NoneType | lmgrd 未监听 1055，或 `niLxiDiscovery` 抢占 1055 |
| 昨天能用今天不能用 | 开机时 NI 服务先起，占住 1055；Ansys 自启动项失败 |
| `ANSYSLMD_LICENSE_FILE` 正确但仍失败 | 服务在 10570，环境变量却指 1055（或反之），版本不匹配 |

## 一键处置

```powershell
# 杀掉占用 1055 的进程并重启 license 服务（需管理员）
tools\env\fix_ansys_license_oneclick.ps1

# 只启动服务
tools\env\start_ansys_license.ps1

# 自启动项安装 / 守护任务
tools\env\ansys_license_autostart.ps1
tools\env\install_guard_task.ps1
tools\env\guard_ansys_license.ps1
```

脚本细节与手工步骤见 `tools/env/README_ansys_license.md`（工具自带文档）。

## 验证

```powershell
Get-NetTCPConnection -LocalPort 1055 -State Listen
$env:ANSYSLMD_LICENSE_FILE   # 必须是 1055@localhost
```

## 已知坑

1. `niLxiDiscovery` 设为手动（Manual）后，开机顺序不再稳定——守护任务才是可靠解。
2. 自启动项写在 HKCU `Run`（`AnsysLicenseDaemon10570`）与启动文件夹，但脚本现在优先 1055；
   两处端口不一致时以环境变量为准。
3. PowerShell 里 `$pid` 是只读自动变量，脚本内不可赋值。

## 与仿真流程的关系

许可证不稳会让 AEDT 会话在求解中途断开，产出的 `.aedb` 可能只写了一半。
遇到"工程打不开 / EDB 损坏"，先确认许可证正常，再用 `--skip-ports` 重新生成工程，
不要在手改过的工程上继续叠加修改。
