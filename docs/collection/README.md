# ChemAI 首批研发数据标准与采集包 v0.1

**专业审查候选版｜Schema `0.1-rc.1`｜示例均为 SYNTHETIC。**

| 谁在使用 | 从哪里开始 | 要完成什么 |
|---|---|---|
| 数据结构审查者 | [专业审查导读和意见表](review.md) | 核对记录粒度、关联、版本、来源和采集负担，记录问题及影响 |
| 工厂研发、实验及检测人员 | [首批资料索取与填写指南](factory-guide.md) | 选一条现有产品优化过程，找出可对应的方案、执行及检测资料 |
| 技术侧与资料管理员 | [字段字典](fields.md) · [契约和准入](contract.md) · [验证记录](verification.md) | 将受权资料映射为候选，核对证据、版本与时间，再按用途生成输出 |

[中文空模板](../../data/rd_collection_v01/template.zh.xlsx) · [完整合成填写示例](../../data/rd_collection_v01/example.zh.xlsx) · [合成标准记录](../../data/rd_collection_v01/synthetic.json) · [机器字段规范](../../data/rd_collection_v01/schema.json)

首批走查优先现有产品性能优化。竞品复刻沿用同一结构，分别登记参考样品、表征事实和待验证假设。采集和技术验证均与具体算法无关。本候选版提供中文人工采集、结构化合成记录校验、数值示例和带来源的上下文。真实资料的接收及使用须独立授权，模型输出和工厂业务口径须由相应人员核验。

在仓库根目录运行以下命令，输出目录应尚未存在。压缩包附带两种输出的同源示例，可直接阅读。

```bash
PYTHONPATH=src python -m chem_ai_poc.rd_collection \
  data/rd_collection_v01/schema.json data/rd_collection_v01/synthetic.json \
  --policy decision_replay --cutoff 2026-11-05T23:59:00Z --output /tmp/chemai-43-rc1
```

两种用途由 `--policy decision_replay|retrospective` 明示。后续更正可在更晚截止点看到，原截止点仍返回原记录。上一版证据及复现入口见[验证记录](verification.md)。
