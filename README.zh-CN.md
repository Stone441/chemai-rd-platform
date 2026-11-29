# ChemAI R&D Platform — 涂料助剂 AI 研发平台

**[English](README.md)** | **简体中文**

> 聚焦**涂料助剂**（消泡剂、分散剂、润湿流平剂等）细分赛道的 AI 研发平台。融合大语言模型（LLM）化学推理与异常交叉核验、确定性工程规则校验以及结构化两级混合数据底座，将“对标产品复刻”与“已有配方优化”沉淀为可追溯、可复用的企业研发闭环。

## 一、 系统全景总览

![涂料助剂 AI 研发系统全景总览图](docs/assets/01_system_overview_zh.drawio.png)

*可编辑源文件：[中文 Draw.io](docs/assets/architecture_zh.drawio) · [English Draw.io](docs/assets/architecture_en.drawio)（拖入 [app.diagrams.net](https://app.diagrams.net/) 即可编辑）。*

## 二、 核心业务机制

涂料助剂研发遵循**两级混合谱系**：先制备助剂本体（`助剂制备`），再按比例加入基础涂料制样（`应用制样`），最后分别测试助剂本体与涂膜性能（`测试结果`）。

系统明确划分**两条独立研发入口（二选一）**：
* **入口 A：对标产品复刻（无自有配方起点）**：必选「性能目标 + **第三方检测中心成分解析报告/图谱** + 原料/设备限制」，可选「竞品 TDS/MSDS」。AI 会先对检测中心的解析报告做**双重交叉查错**，标出明显化学或比例异常，再生成候选配方与制备路线。
* **入口 B：已有配方优化（有历史实验起点）**：必选「性能目标与调整范围 + 基准配方 + 实际工艺 + 历史测试结果」，生成定向优化方案并闭环迭代。

## 三、 仓库文档导航

| 模块分类 | 文档链接（中 / 英） | 用途说明 |
| :--- | :--- | :--- |
| **交互式原型** | [在线体验 Demo（GitHub Pages）](https://stone441.github.io/chemai-rd-platform/) · [源码 HTML](docs/demo/index.html) | 中英双语端到端演示（M1–M8 闭环 + 6 个企业私有研发库） |
| **系统架构图** | [全景图](docs/assets/01_system_overview_zh.drawio.png) · [4 泳道图](docs/assets/02_swimlane_workflow_zh.drawio.png) · [Draw.io](docs/assets/architecture_zh.drawio) | 系统全景与 4 泳道分工可视化图表（GitHub 可直接预览） |
| **模块功能说明** | [架构与模块说明](docs/zh/01_architecture_modules.md) · [EN](docs/en/01_architecture_modules.md) | 详述 M1–M8 模块定位、左右对照核对页、AI 解析报告查错与防呆红线 |
| **数据库设计** | [数据库 ER 规范](docs/zh/02_database_schema.md) · [EN](docs/en/02_database_schema.md) | ER 关系图与 12 张核心表（6 张共享资产库 + 6 张工作流表）字段规范 |
| **MVP 与规划** | [MVP 开发规划](docs/zh/03_mvp_roadmap.md) · [EN](docs/en/03_mvp_roadmap.md) | 三期演进路线、MVP 必做/暂缓清单、验收门槛与 5 项开放技术决策 |
| **工厂采集表** | [数据采集表 V2 (.xlsx)](docs/templates/coating_additive_data_collection_v2.xlsx) | 与最新架构对齐的精排 6 表模板（黄/蓝/绿/灰分色，拆解原料规格、计量基准与基础涂料母批） |
| **行业标杆调研** | [Citrine 调研报告](docs/zh/04_citrine_research_report.md) · [EN](docs/en/04_citrine_benchmark.md) | Citrine Informatics 全栈技术架构、GEMD 模型与商业模式调研 |

## 四、 当前推进阶段

当前处于 **Phase 1（MVP）启动前对齐阶段**：
1. 基于 V2 模板与合作工厂确认首期助剂品类与采集口径，获取 5–10 份真实脱敏检测报告/TDS 附件；
2. 联合开发与研究团队拍板 [MVP 开发规划](docs/zh/03_mvp_roadmap.md) 中的 5 项开放技术决策（`ADR-01` 至 `ADR-05`）；
3. 启动 6 周单品类（如水性消泡剂）MVP 闭环开发与工厂试点。
