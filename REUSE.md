# 建库流程与复用说明

## 从史料到图谱

1. **登记来源。** 保存本地资料于 `02-sources/`，或记录机构原页 HTTPS 地址。为每项资料分配稳定的 S 编号，写清作者或机构、标题、版次或藏品号及来源类型。引文定位精确到印刷页码、网页段落或目录字段。
2. **抽取候选。** 将同一段里的多个命题分开记录。每条关系至少写清适用时间、两端实体、关系名称、出处、短引文和转述。AI 可辅助分句、提出候选和整理字段。以 [C01 样例](examples/C01-修订示例.json) 为格式参考，拟定候选 JSON。
3. **暂存和筛查。** 运行 `stage` 检查编号、字段、来源、实体和关系类型。相同时间下主语、关系、宾语都相同的记录视为重复。同一主语在同一时间出现不同主要购买者、制造方或生产方时，提示疑似冲突，需先核实来源对时间、型号或适用范围的限定。多个来源并不自动增加一条关系。可保留原 E 编号，并在修订理由中说明补证。
4. **对照原文复核。** 运行 `review` 回看原文与候选表达，实际核对短引文和上下文后，再使用 `apply` 填写复核者、日期和核验结果。修订记录保留前后两版。复核者栏记录实际执行原文核对的人。
5. **重建输出。** 运行 `build` 统一生成 CSV、JSON、离线动态图谱和统计。打开图谱回查行号，核对研究表达与原文关系。

## 在 Windows 上演练

先在此目录打开 PowerShell。以下命令会把**示例候选**存入 `inbox/`，方便看出正式库与候选的区别。若仅查看现成结果，跳过 `stage`。

```powershell
python -X utf8 kb.py check
python -X utf8 kb.py stage "examples/C01-修订示例.json"
python -X utf8 kb.py review C01
```

上面的 C01 用教材第 315 页补写 E05 的“23 例样板间”，保留原命题编号。需要正式入库时，在核对原文后，用下列格式登记实际复核信息，替换尖括号中的示意值。

```powershell
python -X utf8 kb.py apply C01 --reviewed-by "<实际复核者>" --reviewed-on "<YYYY-MM-DD>" --note "<核对到的原文位置和结论>"
python -X utf8 kb.py build
```

正式数据保存在 `data/library.json`。`apply` 完成后再运行 `build`，对外展示文件才会跟上新数据。重复运行 `apply` 会提示候选已经处理。修订基线发生变化时须重新整理候选。建议在同一项目副本中按顺序操作。

## 数据字段

| 字段 | 含义 |
| --- | --- |
| `candidate_id` / `operation` / `reason` | C 编号，新增 `add` 或修订 `revise`，以及理由 |
| `edge.id` / `year` | E 编号和资料支持的时间，可以是具体年份或时期 |
| `source` / `relation` / `target` | 主语、明确的关系类型、宾语 |
| `source_id` / `locator` | S 编号、印刷页码或机构网页字段 |
| `quote` / `evidence` | 原文短引文及忠实转述，转述保留必要的比较对象和限定语 |
| `new_nodes` | 可选。新增实体数组，每项为 `{"id":"实体名称","kind":"六类之一"}` |
| `new_sources` | 可选。用 S 编号为键，每项填写 `reference`、`type` 以及 `url` 或 `local_file` |

当前六类实体是人物与群体、机构、展览与文本、产品与空间、概念与风格、受众与结果。同名的 Praktika 餐具与储物柜单独著录。同一对象优先复用既有规范名称。关系词表及疑似冲突规则见 `data/library.json`。新增关系类型时应先说明定义和边界，再把名称登记进词表。

## 维护正式知识卡

上述 `kb.py` 命令维护原作业的关系视图。正式知识卡维护入口为 `05-scripts/kds.py`。

1. 在 `02-sources/registry.yml` 登记正式卡片使用的资料。现有 `.yml` 使用 YAML 兼容的 JSON 写法，因此运行时无需第三方包。
2. 按 `01-rules/README.md` 检索并准入。准入记录编辑于 `04-processing/catalog/admission.json`。在 `03-knowledge/units/cards.json` 维护卡片原始字段，陈述和九列证据分别录入 `03-knowledge/evidence/claims.json`、`evidence.json`。
3. 原文核验后如实写入 `_review.yml` 与 `_claim_reviews.jsonl`。多段合读在 `_support_bundles.yml` 写清证据各自支持什么。只有实际判读完成后，才用 `python -X utf8 05-scripts/kds.py fingerprint <陈述编号或E号>` 取新指纹，替换对应审阅记录。
4. 授权入库的原关系还需在 `_relation_reviews.jsonl` 判读，确保端点各有知识卡并满足 `01-rules/predicates.yml`。原关系变动时，旧判读指纹失效，重建后会从正式图移出，待重新核验。原视图仍留存该关系。
5. 研究主题写入 `03-knowledge/structure/structure.json`，注明成员、证据行号与边界。当前总领域仅作导航，标为暂定范围。

```powershell
python -X utf8 05-scripts/kds.py status
python -X utf8 05-scripts/kds.py build
python -X utf8 05-scripts/kds.py check
python -X utf8 05-scripts/kds.py show liljebla
```

卡片 Markdown、卡片证据表、图谱、索引与补充说明由 `build` 生成。知识卡数和原图的关系数分别核算。在 `coursework/建库系统补充说明.md` 可以查看交付口径。

## 核验与复现

脚本检查结构、重复、疑似冲突及本地出处文件是否存在。语义是否忠于来源、来源是否足够支持史论结论，仍由原文核验决定。四项资料中的网络来源可由图谱点回机构原页，教材来自项目随附摘页。

```powershell
python -X utf8 self_check.py
```

这个命令把项目复制到临时目录，演练候选暂存、查看、登记和重建，并检查重复与疑似冲突能否拦截。演练使用明确标记的测试记录，正式库仍保留原有 35 条关系。原课程报告的抽检记录与本系统上线后的新增记录分开计算。

本包的教材摘页供课程核验。若另行整理公开仓库副本，可用书目信息和页码保留定位，并按授权范围处理附件。
