# 参数化版图到 HFSS 3D Layout

版图生成器将设计参数展开为毫米坐标的 `shapes` 和 `ports`。`metadata.params` 保留生成参数，供重新生成版图使用。HFSS 从展开后的图元建模。SVG 与同版本 JSON 放在一起，供版图审核。

| 输入 | 内容 |
| --- | --- |
| Layout JSON | `layout_id`、`units`、板框、铜图元、过孔、端口位置及附着信息 |
| Stackup JSON | 叠层厚度、材料、信号和参考地层、过孔起止层 |
| 项目配置 | `hfss.port_type`、`hfss.gnd_boundary_mode`、setup、sweep 和 `hfss.setup_args` |

## 端口契约

`--port-type layout` 读取 `ports[].metadata.hfss`。项目也可以用 `hfss.port_type: "layout"` 启用。每个端口声明唯一 `name` 和 `number`、毫米坐标 `x` 和 `y`，以及可选的 `orientation_deg`。

- `edge-gap` 和 `wave` 使用 `primitive` 和从零开始的 `edge` 附着到铜边。对多边形，边 `i` 连接第 `i` 个顶点和下一个顶点，末边闭合到首顶点。矩形采用 AEDT 的边编号 `0=上`、`1=左`、`2=下`、`3=右`。生成器应随几何重新计算边索引。
- `pin-gap` 使用端口坐标、方向以及信号和参考层。默认使用叠层的 `signal_layer` 和 `reference_ground_layer`。可在 `metadata.hfss` 中显式指定这两个层名。Gap 端口构建时会回读 AEDT 选中的参考层，层名不符会报错。
- `metadata.hfss.differential_pairs` 可声明 `name`、`common_name`、`positive`、`negative`、`differential_reference_ohm` 和 `common_reference_ohm`。正负极引用端口名。省略阻抗时分别使用 100 Ω 和 25 Ω。

## 构建

```powershell
python tools/hfss/run_hfss3dlayout_filter_verdict.py --project-id <项目ID> `
  --layout <版图JSON> --project <输出工程.aedt> --out-dir <输出目录> `
  --build-only --validate-design
```

`--dry-run` 输出解析后的叠层、端口计划和扫频配置。`--write-manifest` 保存运行记录，`--run-dir` 可指定其目录。`--validate-design` 调用 AEDT 校验并记录返回状态及消息。校验失败时命令返回非零状态，已保存的工程可用于诊断。

`diff_cpwg_tlf50` 的两份 V6 JSON 使用同一个入口。P1_T1 和 P1_T2 附着到两根输入线端部，P2 和 P3 附着到信号焊盘外缘，四端口均以 L2 为参考。
