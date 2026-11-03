# ChemAI 协作系统｜实施状态

2026-11-03 建立 [私有仓库](https://github.com/Stone441/chemai-rd-platform) 和 [私有 Project](https://github.com/users/Stone441/projects/1)。实时状态以 Project 为准；此文档是实施快照。

项目字段包括工作状态、Acceptance、Work Type、Phase、Priority；负责人使用 GitHub assignee，证据、依赖、阻塞原因和解除条件记录在 Issue。视图包括 Roadmap、Task Board、Blockers & Decisions、Research & Findings、Deliverables，以及补充的 Decisions。Blockers & Decisions 筛选 Blocked；Decisions 筛选全部 Decision，避免状态变化后遗漏决策。Roadmap 是里程碑表，不含虚构时间；后续阶段仅作路线占位。

任务包含 Gate 1、Gate 2、D0-T、D1 T00–T11、F01–F13 以及 D2–D5。历史范围只代表技术验证；T05 部分实现，T09 的完整验收待核验，T10、T11 受授权和准入阻塞。[D1 实施证据](https://drive.google.com/file/d/10yEYKRilcYB6DaQzq8sCWBea0QBhr9iG/view)记录 41 passed、0 skipped，仅为合成软件测试。

主要任务顺序和试点授权阻断已用 GitHub 原生 blocked-by 关联；其他条件仍需阅读 Issue。项目自动添加仓库 Issue；实际新增后必须回读并设置字段。已关闭“状态 Done 自动关闭 Issue”规则；默认 Issue 关闭或 PR 合并可能改变工作状态，但不改变独立 Acceptance。Business Accepted 仅由有权业务负责人确认。已分配人员、工厂批准和产品验收均不应推断。

[TEAM_GUIDE.md](TEAM_GUIDE.md) 是团队操作说明；[AGENTS.md](AGENTS.md) 是后续 Codex/Hermes 的执行规范。每周直接审阅和更新原 Issue 与 Project，不重复录入状态。具体记录、变更、验证和剩余事项以协作建设 Issue #1 为准。

本地旧版快照和验证产物不提交、不覆盖。当前 `.gitignore` 默认拒绝所有未明确放行的文件；任何代码或数据进入版本控制前须逐项审查和调整允许列表。首个提交仅包含协作文档，随后将经审查的合成源码、测试、示例与空模板单独纳入 Git；不代表已完成全面安全审计。
