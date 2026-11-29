# Ansys/HFSS 许可证端口冲突：处理手册

## 现象

- AEDT 能启动，但插入 HFSS 设计时 `active_design` 返回 `None`，或求解中途报许可证错误；
- `ANSYS_License_Manager` 服务长期 `Stopped`，系统日志每次开机都有 **7000 + 7009**（等待服务连接超时 45 s）；
- `Get-NetTCPConnection -LocalPort 1055` 看到的属主不是 `lmgrd`，而且常常还有一条
  `127.0.0.1:1055 ESTABLISHED` —— 那是 Ansys 客户端连到了占端口的 NI 进程上。

## 根因

`ansyslmd.lic` 第一行写死端口：

```
SERVER localhost B025AA5AFD23 1055
```

Windows 上端口是**先到先得**，没有“把这个端口保留给某个程序”的机制（防火墙只管入站连接，
`netsh ... excludedportrange` 会把 lmgrd 一起挡掉，都不解决问题）。NI 的组件在开机早期就绑
`0.0.0.0:1055` 并且一直持有：

| 时间 | 占用者 | 服务 |
|---|---|---|
| 2026-11-25 | `niLxiDiscovery.exe` | `niLXIDiscovery` |
| 2026-11-26 | `nimxs.exe` | `mxssvr`（NI Configuration Manager，`Auto`，开机先于登录脚本启动） |

所以**按进程名/服务名修一次只能管一次**：NI 下次换一个组件、换一个服务，问题就回来。

## 策略：只认端口，不认名字

判定规则只有两条：

1. 谁在 1055 上（任何 socket 状态，包括 `Bound`）—— 反查它的服务，停掉服务/杀掉进程；
2. 它是不是 HFSS/Ansys 的许可进程 —— 是按安装路径或 `-c ...ansyslmd...` 参数判定。
   是就**保留不动**，不是就**停掉**。

这条规则很重要：本机同时还有 CST、Keysight EEsof(ADS)、SolidWorks 的 `lmgrd.exe`
（`CST License Manager` / `EEsof FlexNet License Server` / `SolidWorks Flexnet Server`），
按镜像名 `lmgrd` 判断会误杀；按“是不是 Ansys 许可进程”判断才安全。

被停掉的服务启动类型改成 `Disabled`（默认），并把原值记进
`.simads/license/evicted_services.json`，`-Restore` 可原样还回去。

## 脚本

| 脚本 | 权限 | 用途 |
|---|---|---|
| `tools/env/fix_ansys_license.cmd` | 双击（内部 UAC） | 一键修复 + 安装开机守卫 |
| `tools/env/fix_ansys_license_oneclick.ps1` | 管理员 | 本体；`-DryRun` 只预览，`-Restore` 把 NI 服务还回去 |
| `tools/env/guard_ansys_license.ps1` | SYSTEM（由计划任务带起） | 端口守卫：踢走占用者、许可服务没起来就拉起来 |
| `tools/env/start_ansys_license.ps1` | 普通用户 | 旧的登录时启动器（10570 兜底），新方案下不再需要，`-Restore` 时代码仍可用 |

一键修复做四件事：

1. 按端口找出 1055 的占用者 → 停服务 / 杀进程 → 启动类型改 `Disabled`（`-OwnerStartup` 可选 `Manual`/`Keep`）；
2. 等端口真正可绑，直接拉起 `lmgrd`（`ANSYS_License_Manager` 的服务壳不会向 SCM 报 `SERVICE_RUNNING`，只能 7009，所以不靠它）；
3. 校验 1055 的属主确实是 `lmgrd` 且有 `ansyslmd` 子进程，否则报错退出；
4. 把用户级 + 机器级 `ANSYSLMD_LICENSE_FILE` 指回 `1055@localhost`，清掉 10570 的绕过（HKCU Run + 启动文件夹快捷方式）。

## 开机自动拉起

`-InstallGuard`（**默认就装**，`-NoGuard` 跳过）注册计划任务 `AnsysLicensePortGuard`：
`AtStartup` / `SYSTEM` / 最高权限 / 循环 30 s。

每轮只做一件事，按端口判断：

- 1055 没人监听 → 拉起 `lmgrd`（**服务没起来就自动拉起**）；
- 1055 是 `lmgrd` 且有 `ansyslmd` → 正常，不动；
- 1055 是 `lmgrd` 但 `ansyslmd` 死了 → 重启它；
- 1055 被别的进程/服务占 → 停掉（服务改 `Disabled` 并记原值），再拉起 `lmgrd`。

所以重启机器后即使 NI 抢先，也会在 30 s 内被踢走并恢复许可服务。

## 常用命令

```powershell
# 预览（不需要管理员，不改任何东西）
powershell -ExecutionPolicy Bypass -File tools\env\fix_ansys_license_oneclick.ps1 -DryRun

# 修复 + 装守卫（弹 UAC）
tools\env\fix_ansys_license.cmd

# 只停不禁：NI 服务改成 Manual，需要时自己 Start-Service
tools\env\fix_ansys_license.cmd -OwnerStartup Manual

# 把 1055 还给 NI：卸载守卫 + 停 lmgrd + 恢复服务启动类型（用 NI MAX 前跑这个）
tools\env\fix_ansys_license.cmd -Restore

# 只卸载守卫
tools\env\fix_ansys_license.cmd -RemoveGuard

# 手动跑一轮守卫（排错用）
powershell -ExecutionPolicy Bypass -File tools\env\guard_ansys_license.ps1 -Once
```

## 验证

```powershell
# 属主必须是 lmgrd，不是 nimxs / niLxiDiscovery / 其它
Get-NetTCPConnection -LocalPort 1055 | Select-Object LocalAddress,LocalPort,State,OwningProcess
Get-Process lmgrd,ansyslmd | Select-Object Id,ProcessName
[Environment]::GetEnvironmentVariable('ANSYSLMD_LICENSE_FILE','User')
Get-ScheduledTask -TaskName 'AnsysLicensePortGuard' | Select-Object TaskName,State
Get-Content .simads\license\guard.log -Tail 10
```

日志：`.simads\license\fix_oneclick.log`、`.simads\license\guard.log`。

## 副作用与回退

- 守卫会把占 1055 的服务设成 `Disabled`：NI-VISA 会自己在别的端口上工作，不受影响；
  受影响的是 **NI MAX / 设备配置界面**。需要 MAX 时跑 `-Restore`，用完再 `fix_ansys_license.cmd`。
- `-OwnerStartup Manual` 只把服务改成按需启动：不会开机抢端口，但手工开 NI 软件仍会启动它。
- 全部回退：`fix_ansys_license.cmd -Restore`，再按需把 `ANSYSLMD_LICENSE_FILE` 改回原值。

## 注意

- 已经打开的 AEDT/Explorer 不会重读环境变量，**修复后要重启 AEDT**（或注销重登）。
- 守卫是 `SYSTEM` 计划任务，改脚本路径/许可证路径后要重新跑一次 `fix_ansys_license.cmd` 刷新任务参数。
- 脚本判“是不是 Ansys 许可进程”看安装路径（`-LicenseFile` 往上两级）或 `ansyslmd` 参数，换 Ansys 安装位置时同步改 `-LicenseFile`。
