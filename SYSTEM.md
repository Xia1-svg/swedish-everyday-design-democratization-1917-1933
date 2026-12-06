# 瑞典日用设计改革知识蒸馏系统

课程《设计史论》｜专题 瑞典日用设计改革｜提交者 肖宇

本项目保留原作业 4 项来源、35 条关系、38 个图谱节点，并按手册补齐独立知识卡、九列证据表、审阅记录和研究问题。当前知识卡层有 20 张卡、25 条卡片陈述、26 行证据、14 条正式卡间关系和 4 个研究问题。另有两项书目用于核对出版物。Windows 上解压整个项目后，双击 [知识卡浏览器](06-ui-preview/index.html) 即可按名称和引文检索。

## 仓库阅读说明

教材摘页与逐页提取文本保存在本地课程提交包中。如需运行涉及教材原文的校验，请先从完整提交包恢复这两份材料至 02-sources。

## 提交入口

| 内容 | 打开 |
| --- | --- |
| 完整建库流程与字段说明 | [REUSE.md](REUSE.md) |
| 手册与项目的实际对应 | [建库系统补充说明](coursework/建库系统补充说明.md) |
| 正式知识卡与研究问题 | [知识卡浏览器](06-ui-preview/index.html) · [研究结构 JSON](03-knowledge/structure/_index.json) |
| 正式关系图 | [正式知识卡图谱](03-knowledge/graph.html) |
| 原课程图谱 | [原专题动态图谱](outputs/动态知识图谱.html) |
| 当前知识关系表 | [知识关系.csv](outputs/知识关系.csv) |
| 原作业数据统计 | [建库统计.md](outputs/建库统计.md) |
| 来源目录、字段与校验规则 | [来源登记](02-sources/registry.yml) · [建库规则](01-rules/README.md) |
| 教材摘页 | [教材核验摘页.pdf](02-sources/教材核验摘页.pdf) |
| 建设报告与论文 | [建设报告](coursework/知识库建设报告.docx) · [专题论文](coursework/专题史论论文.docx) |

## 第一次使用

浏览成果只需浏览器。更新数据需要 Python 3.10 或更新版本，脚本只用 Python 标准库。在这个文件夹打开 PowerShell，运行：

```powershell
python -X utf8 kb.py check
python -X utf8 05-scripts/kds.py check
python -X utf8 kb.py trace E13
python -X utf8 kb.py trace E14
```

若 Windows 上使用 Python Launcher，把开头的 `python` 换成 `py -3`。E13 和 E14 分别记录蓝色百合的目标受众和实际主要购买者，可以对照第 315 页查看如何从同一页抽取两个条目。新史料怎样暂存、复核和入库，见 [REUSE.md](REUSE.md)。

原课程作品留存在原作业目录，同时在本包内附有交付时的纸面文件。后续运行 `build` 更新数据输出，论文和纸面报告仍需按实际修订内容编辑。
