# MTS-500 BRD 导入闭环验证报告

- 日期：2026-12-03
- 目标：验证 ADS「直接导入 Cadence Allegro .brd」功能是否正常（不转 DXF / ODB++）
- 结论：**功能正常**。ADS 2027 通过 Cadence Partner Extracta 成功解析 MTS-500.brd 并生成完整 ADS 库/单元/基板。

## 验证方式

走的是 GUI「File > Import > BRD」完全相同的执行路径：
ADS Python API `keysight.edatoolbox.ads.ADS.import_brd()` → AEL `de_read_brd_file()` →
Cadence `partner_extracta.bat`（`extracta.exe -+`）→ 生成 extracta 数据 → ADS 建库建单元。

新增自动化脚本：`tools/ads/ads_import_brd_file.py`（可重复执行、非图形模式）。

复现命令：

```powershell
E:\Hardwave\Keysight\ADS2027\tools\python\python.exe `
  F:\AI_SIM\ADS_AUTO_SIM\tools\ads\ads_import_brd_file.py `
  --brd H:\14.OVLWork\OVLINK_REVIEW\MTS-500\MTS-500.brd `
  --workspace-root F:\AI_SIM\ADS_AUTO_SIM\projects\MTS-500\ads_ws `
  --workspace-name MTS500_verify
```

## 结果（两次独立运行一致）

| 项目 | 值 |
|---|---|
| ADS 版本 | ADS 2027（version 650） |
| Cadence Allegro | SPB 24.1（`extracta` 24.1-S008） |
| 输入 | `H:\14.OVLWork\OVLINK_REVIEW\MTS-500\MTS-500.brd`（24.1 格式，3.4 MB） |
| 导入耗时 | 约 30 s |
| 输出工作区 | `projects/MTS-500/ads_ws/MTS500_verify`（首次验证为 `MTS500_wrk`） |
| 库 | `MTS-500_lib`，**85 个 cell** |
| 顶层单元 | `%M%T%S#2d500`（即 MTS-500），`layout.oa` = **2,817,988 字节** |
| 器件实例 | **294** 个（`MTS-500_lib_component_list.csv`） |
| 基板/工艺 | `MTS-500.subst`、`tech.db`、`materials.matdb`、`library.tech` |
| extracta 中间数据 | COMPONENT / COMPONENT_PIN / COMPOSITE_PAD / FULL_GEOMETRY / GEOMETRY / LAYER / SYMBOL + extract.log |

两次运行产物结构与体量一致，说明导入稳定可复现，不是偶然成功。

## GUI 报「Partner Extracta was not found」的根因

- `extracta.exe` / `partner_extracta.bat` 一直在：`E:\Hardwave\Cadence\SPB_24.1\tools\bin`，`partner_extracta.bat -version` 输出 `Tool: extracta 24.1-S008`。
- 但 ADS 进程需要一个**有效的 `CDSROOT`**（或 PATH 中含 `<CDSROOT>\tools\bin`）才能定位该工具。
- 排障时发现 `CDSROOT` 曾被写成 `E:\Hardwave\Cadence\SPB_24.1;E:\Hardwave\Cadence\SPB_24.1\tools\bin;`（一个变量里塞两条路径、带分号），这是非法目录；同时 PATH 里缺 Cadence bin。因此即使重启电脑，GUI 仍报“未找到”。
- 现已修正：`CDSROOT=E:\Hardwave\Cadence\SPB_24.1`；用户级和机器级 PATH 均含 `...\SPB_24.1\tools\bin`；ADS `bin` 下也放了一份自包含的 `partner_extracta.bat` 兜底。

## GUI 使用建议

1. 彻底退出 ADS（任务管理器确认 `ads.exe` 结束）后重新打开；
2. 导入 `MTS-500.brd`（不需要降到 17.4 的副本）；
3. 若仍报同样错，用桌面 `启动ADS(带Allegro).bat` 启动 ADS 再试（该脚本显式设置 CDSROOT/PATH）。

## 产物位置

- 工作区：`F:\AI_SIM\ADS_AUTO_SIM\projects\MTS-500\ads_ws\MTS500_verify`
- 验证脚本：`F:\AI_SIM\ADS_AUTO_SIM\tools\ads\ads_import_brd_file.py`
- 组件清单：`...\MTS500_verify\MTS-500_lib_component_list.csv`
- extracta 明细：`...\MTS500_verify\MTS-500_extracta_files\`
