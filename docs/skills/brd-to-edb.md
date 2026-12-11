# Skill：.brd → .aedb（Cadence Extracta 导入）

Status: Active v1.0
Domain: SKILL
Canonical: `docs/skills/brd-to-edb.md`
Related: `docs/diff_cpwg/03_M1_ENV_GATE.md`（F1）、`docs/TOOL_REGISTRY.md`
Last updated: 2026-12-12

## 何时用

要把 Cadence 板卡导入 HFSS 3D Layout（`.brd` → `.aedb` / `.aedt`）时。

## 症状与根因

| 症状 | 根因 | 处置 |
|---|---|---|
| `Error: Extracta version could not be identified` | Cadence 的 `extracta.exe` 不在 PATH | 把 `...\SPB_24.1\tools\bin` 加入 PATH |
| 导入卡住/超时 | AEDT 在等 PATH 解析 | 同上，先验证 PATH |
| 导入成功但叠层是 FR-4 0.2 µm 占位 | 板卡没带叠层信息 | 在 3D Layout 里按阻抗表重建叠层 |

## 验证步骤

```powershell
# 1) PATH 里必须有 extracta
where.exe extracta
# 2) 版本可查（不需要 AEDT）
& "...\SPB_24.1\tools\bin\extracta.exe" -version
# 3) 受控对照：只加 PATH（不加 CDS_INST_DIR）→ 导入应成功（实测约 19 s，0 error）
```

## 记录

- 只设 `CDS_INST_DIR` 而不改 PATH：**同样报错**——说明 AEDT 调用的是 PATH 查找，不是环境变量。
- 机器级 PATH 写入需要管理员权限；改为用户级 PATH + `launch_aedt_with_extracta.cmd` 启动器。
- 导入后的 `.aedb` 里，线宽/层/网络信息可用 pyedb 直接量（见 `projects/dsp_cpwg_baseline/evidence/board_widths.json`）。

## 验收

`Translator.log` 里 0 个 error，`.aedb` 能被 `Edb(...)` 打开且 `edb.nets` 数量与 .brd 一致。
