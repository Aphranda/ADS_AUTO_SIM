# ADS_AUTO_SIM 项目约束

## 报告页脚

本项目后续输出的报告遵循 [统一报告模板的页脚约束](docs/REPORT_TEMPLATE.md#项目统一页脚)，包括模型说明、阶段汇报、仿真分析与交付报告。每页左侧显示项目名 ADS_AUTO_SIM，中央显示 https://github.com/Aphranda，右侧显示页码及总页数。三项统一用浅灰色。每页在白色留白中加入一个纯白色、可检索的 Aphranda 个人标签。封面、附录和图版同样适用。

PDF 使用可点击链接，交付前核查每一页。ReportLab 可复用 src/simads/reports/footer.py。更新报告时同步替换交付包内的 PDF，确保文件哈希一致。
