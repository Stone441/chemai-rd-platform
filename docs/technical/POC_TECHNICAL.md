# ChemAI 团队项目入口

[项目看板](https://github.com/users/Stone441/projects/1) · [团队协作指南](../../TEAM_GUIDE.md) · [正式文档与证据](https://drive.google.com/file/d/14ySjAjzyG7OgnToEcd_Dhr9Mr5-jhIEw/view)

当前为 D1 第一阶段；技术验证仅使用合成数据。任务进度、负责人、阻塞及验收以项目看板为准。真实工厂数据及试点需另获授权和业务确认。以下保留原有 POC 说明。

---

# Citrine 方法参考：GEMD + Lolo 最小验证项目

> 仅用于确认开源接口和工程数据流。**所有样本完全由程序模拟，不是化工实验数据。** 生成的性能分数是人为编造的数学函数，不代表任何真实材料性能、安全性、优化能力或预测精度。

## 本项目包括

- `src/chem_ai_poc/gemd_probe.py`：**可选** GEMD 2.x 原生 Process、Material、Ingredient、Measurement 的 Spec/Run 图对象、JSON 序列化、恢复与引用检查。直接依赖 `gemd`；不调用 Citrine API。
- `src/chem_ai_poc/lolo_probe.py`：**可选** `lolopy` 随机森林拟合，`predict(return_std=True)` 输出均值和标准差，并检查基本形状与数值有效性。
- `toy_data.py`、`baseline.py`、`candidate.py`：**核心** 生成合成配方、按配方族隔离训练与测试集、训练 Ridge / scikit-learn RF、生成满足演示约束的候选并排序。
- `tests/`：数据质量、组间隔离、预测与候选约束的自动测试；GEMD/Lolo 缺包时显式跳过。

## 建议在 Mac 上运行

推荐 Python 3.12（此为建议，`gemd` 和 `lolopy` 版本兼容性以实际安装测试为准）。请先安装 Java；lolopy 文档要求 JRE 1.8 或以上。不要直接在生产环境安装。

```bash
cd citrine-gemd-lolo-poc
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[tests,probes]'
python run_all.py
python -m pytest -q
```

没有 Python 3.12 时，可使用当前系统支持的 `python3` 创建虚拟环境。若 Java、JVM 架构、numpy 或 lolopy 依赖出现冲突，请记录错误日志，**不要**悄悄切换回 sklearn 并将结果标为 lolopy 成功。

仅运行不涉及 Citrine 官方包的核心演示：

```bash
python -m pip install -e '.[tests]'
python run_all.py
python -m pytest -q
```

若当前机器无法安装依赖，需在可联网环境重试；已安装 `scikit-learn` 的环境也可直接 `python run_all.py`。建议将输出 `outputs/verification_report.json`、终端 pip 错误、Python/Java 版本作为可复现的验证凭据。

## 输出文件

- `outputs/synthetic_experiments.csv`：模拟实验原始表；组分比例相加为 1。
- `outputs/synthetic_candidates.csv`：符合**演示约束**的推荐候选；不是化学可执行配方。
- `outputs/verification_report.json`：各项验证状态，仅明确通过的项标 `pass`，缺依赖则为 `not_run_missing_dependency`。
- `outputs/gemd_graph.json`：只有在 GEMD 探针确实运行通过后才创建。

## 判定标准与局限

1. Core PASS：可运行数据质量检查、跨组留出集的模型拟合、候选规则与排序。这**不代表**对真实实验具有预测能力。
2. GEMD PASS：完成原生 GEMD 图对象的构建与 JSON 往返，原始与恢复对象的 ID、类型和测量对象对材料的引用均一致。
3. LOLO PASS：在独立 JVM 依赖下完成 `fit` 和 `predict(return_std=True)`，输出长度一致且非负、有限。标准差存在**不代表**不确定性已经校准。
4. 全部通过后，下一阶段才是脱敏工厂数据模式映射、缺失和单位处理，以及真实实验分组测试。首轮绝不开展自动下发配方或生产控制。

## 重要参考资料（2026-11-02 查阅）

- GEMD: https://github.com/CitrineInformatics/gemd-python
- GEMD 规范: https://citrineinformatics.github.io/gemd-docs/specification/objects/
- GEMD JSON: https://citrineinformatics.github.io/gemd-python/reference/gemd.json.html
- Lolo: https://github.com/CitrineInformatics/lolo
- lolopy Python usage: https://pypi.org/project/lolopy/
- Citrine Formulations（参考方法，通常调用商业平台 API）：https://citrineinformatics.github.io/citrine-python/formulations_example.html

本项目是独立编写的学习性验证脚手架，**不包含 Citrine 商业优化引擎源代码**。

## Gate 2：本地实验数据适配

Gate 2 的字段要求、工厂最小清单及 GEMD 映射见 [数据要求](https://drive.google.com/file/d/1M_pIJgDefFGtCD1YSogEp9JH67fnAgnS/view)，字段和单位见 [数据字典](https://drive.google.com/file/d/1t4xtydFbv_hi0ieLQ4yXAgwGodQZPYbf/view)，测试与运行说明见 [协作入口与验证资料](https://drive.google.com/file/d/14ySjAjzyG7OgnToEcd_Dhr9Mr5-jhIEw/view)。空模板在 `data/templates/`；`data/synthetic_example/` 完全人为构造，不代表真实化工实验。质量报告通过只表示首版结构规则通过，不等于模型可用。此流程仅本地处理；获得真实数据前不得虚构工厂记录。
