# ChemAI 团队协作指南

[打开项目看板](https://github.com/users/Stone441/projects/1) · [私有仓库](https://github.com/Stone441/chemai-rd-platform) · [正式文档入口](https://drive.google.com/file/d/14ySjAjzyG7OgnToEcd_Dhr9Mr5-jhIEw/view)

GitHub Project 是工作状态的唯一来源，Drive 是正式文档库，微信群用于沟通。访问私有项目和仓库需要已有权限；当前没有自动邀请成员。

- **Roadmap**：查看项目阶段与技术里程碑；不以日期虚构开发承诺。
- **Task Board**：按状态查看任务，点击条目可看负责人、依赖、验收要求和证据。未指派表示尚未分配。
- **Blockers & Decisions**：查看当前 Blocked 的事项、影响和解除条件；**Decisions**：查看所有决策事项，包括不再处于 Blocked 的事项。
- **Research & Findings**：查看技术发现与相关任务。
- **Deliverables**：查看已完成工作范围及其证据。Done 只是工作完成，不等于工厂接受；Acceptance 单独记录。

当前为 D1 第一阶段。T00–T03 有合成软件测试证据；T05 部分实现；T04、T06–T08 待做；T09 还需核对全量标准；T10 和 T11 分别等待授权结构和工厂准入。历史 41 passed、0 skipped 不证明真实工厂验证。F01–F13 均待确认。

## 怎样协作

需要做事时先查找或创建 Issue，写目标、范围、验收条件、依赖及相关文档；负责人由团队实际决定。执行者把进展、阻塞原因和解除条件写在原 Issue，并更新 Project 字段。代码工作关联提交或 PR 和测试证据。发现影响其他工作时建立 Research Issue 并使用原生依赖关联任务；决策注明选项、影响和待决策角色。未确认不得视为批准。

每周花少量时间打开看板：检查上周变化、最重要的阻塞、需要哪位角色决策和下周重点，直接更新原任务，不维护第二套状态表。成员和 Agent 均遵守 AGENTS.md：Technical Verified 要有版本与测试证据；Business Accepted 由有权限的业务负责人记录。GitHub 自动关闭或合并不代表业务验收。

本机已登录 GitHub CLI 时，可运行 `python3 scripts/project_summary.py` 生成只读的实时摘要；脚本不修改项目，也不自动发送或保存结果。
