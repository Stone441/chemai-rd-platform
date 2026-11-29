# ChemAI R&D Platform — 涂料助剂 AI 研发平台

**[English](README.md)** | **简体中文**

> 聚焦**涂料助剂**（消泡剂、分散剂、润湿流平剂等）细分赛道的 AI 研发平台。融合大语言模型（LLM）化学推理与异常交叉核验、确定性工程规则校验以及结构化两级混合数据底座，将“对标产品复刻”与“已有配方优化”沉淀为可追溯、可复用的企业研发闭环。

## 一、 系统全景总览（GitHub 内直接预览）

![涂料助剂 AI 研发系统全景总览图](docs/assets/01_system_overview_zh.svg)

*如需二次编辑架构图，请下载 [`docs/assets/architecture_zh.drawio`](docs/assets/architecture_zh.drawio)（中文版）或 [`docs/assets/architecture_en.drawio`](docs/assets/architecture_en.drawio)（英文版）拖入 [Draw.io](https://app.diagrams.net/) 打开。*

## 二、 核心业务机制

涂料助剂研发天然遵循**两级混合谱系**：先制备助剂本体（`助剂制备`），再按比例加入基础涂料中制样（`应用制样`），最后分别测试助剂本体与涂膜性能（`测试结果`）。

系统明确划分**两条独立研发入口（二选一）**：
* **入口 A：对标产品复刻（无自有配方起点）**：必选「性能目标 + **第三方检测中心成分解析报告/图谱** + 原料/设备限制」，可选「竞品 TDS/MSDS」。AI 会先对检测中心的解析报告做**双重交叉查错**，标出明显化学或比例异常，再生成候选配方与制备路线。
* **入口 B：已有配方优化（有历史实验起点）**：必选「性能目标与调整范围 + 基准配方 + 实际工艺 + 历史测试结果」，生成定向优化方案并闭环迭代。

## 三、 仓库文档导航（单一真源，中英双语对照）

本仓库按职责严格拆分，**仅保留唯一权威的 MVP 开发规划**（已合并历史草稿中的有效验收门槛，无重复冲突文档）：

| 分类 | 中文文档 | English Version | 用途说明 |
| :--- | :--- | :--- | :--- |
| **系统架构图** | [全景图 SVG](docs/assets/01_system_overview_zh.svg) · [4 泳道图 SVG](docs/assets/02_swimlane_workflow_zh.svg) · [Draw.io 源文件](docs/assets/architecture_zh.drawio) | [Overview SVG](docs/assets/01_system_overview_en.svg) · [Swimlane SVG](docs/assets/02_swimlane_workflow_en.svg) · [Draw.io Source](docs/assets/architecture_en.drawio) | 可视化架构与 4 泳道分工图（SVG 可在 GitHub 直接看，Draw.io 用于编辑） |
| **模块功能说明** | [`docs/zh/01_architecture_modules.md`](docs/zh/01_architecture_modules.md) | [`docs/en/01_architecture_modules.md`](docs/en/01_architecture_modules.md) | 详述 M1–M8 模块定位、界面交互（含左右对照核对页与 AI 解析报告查错）与防呆红线 |
| **数据库设计** | [`docs/zh/02_database_schema.md`](docs/zh/02_database_schema.md) | [`docs/en/02_database_schema.md`](docs/en/02_database_schema.md) | ER 关系图与 12 张核心表（6 张共享资产库 + 6 张工作流表）完整字段规范 |
| **MVP 与开发规划** | [`docs/zh/03_mvp_roadmap.md`](docs/zh/03_mvp_roadmap.md) | [`docs/en/03_mvp_roadmap.md`](docs/en/03_mvp_roadmap.md) | **唯一权威 MVP 规划**：三期路线图、MVP 必做/暂缓清单、软件验收门槛与 5 项待拍板技术决策（ADR） |
| **工厂数据采集表** | [`docs/templates/coating_additive_data_template_v2.xlsx`](docs/templates/coating_additive_data_template_v2.xlsx) | [`docs/templates/coating_additive_data_template_v2.xlsx`](docs/templates/coating_additive_data_template_v2.xlsx) | 升级版 V2 中英双语 6 表模板（已拆解表 2 原料结构化规格、新增表 3 计量基准、抽离表 4 基础涂料母批引用） |
| **行业标杆调研** | [`docs/zh/04_citrine_research_report.md`](docs/zh/04_citrine_research_report.md) | [`docs/en/04_citrine_benchmark.md`](docs/en/04_citrine_benchmark.md) | 材料信息学领军企业 Citrine Informatics 全栈技术架构、GEMD 模型与商业模式调研 |

## 四、 当前推进阶段

当前处于 **Phase 1（MVP）启动前对齐阶段**：
1. 基于 `coating_additive_data_template_v2.xlsx` 与合作工厂确认首期助剂品类与采集口径，并获取 5–10 份真实脱敏检测报告/TDS 附件；
2. 联合开发与研究团队拍板 [`docs/zh/03_mvp_roadmap.md`](docs/zh/03_mvp_roadmap.md) 中的 5 项开放技术决策（`ADR-01` 至 `ADR-05`）；
3. 启动 6 周单品类（如水性消泡剂）MVP 闭环开发与工厂试点。
