# 首批研发数据标准与采集包 v0.1

面向工厂研发、实验和检测人员。先按[资料索取与整理指南](factory-guide.md)找一条既有产品优化过程，再用[中文空模板](../../data/rd_collection_v01/template.zh.xlsx)录入新增记录。[完整合成示例](../../data/rd_collection_v01/example.zh.xlsx)演示填写方式。所有示例原料、数值、工艺与凭证编号均为虚构。

- [字段字典](fields.md)供填表和人工映射，机器可读字段定义位于 [schema.json](../../data/rd_collection_v01/schema.json)。
- [契约、准入及映射](contract.md)解释版本、截止时间、数值投影、LLM 上下文和现有系统的衔接。
- [合成标准记录](../../data/rd_collection_v01/synthetic.json)是工作簿和两种输出的共同数据源。v0.1 提供结构化 JSON 校验和投影，历史文件和填好的工作簿由技术人员依据字典人工映射。

从仓库根目录运行以下命令，使用一个尚未存在的输出目录。

```bash
PYTHONPATH=src python -m chem_ai_poc.rd_collection \
  data/rd_collection_v01/schema.json data/rd_collection_v01/synthetic.json \
  --cutoff 2026-11-05T23:59:00Z --output /tmp/chemai-43-example
```

输出为 `numeric_snapshot.json` 和 `llm_context.json`。同一截止时间回放得到相同的数值快照散列。把截止时间改为 `2026-11-07T00:00:00Z` 并更换输出目录，可观察 X1 从 0.76 更正到 0.79。截止前快照仍采用 0.76。两份输出均由本地程序生成，无模型调用。
