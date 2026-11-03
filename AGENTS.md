# ChemAI 协作约定

本项目管理的唯一状态来源为 [GitHub Project](https://github.com/users/Stone441/projects/1)；正式文档在 Google Drive，微信群用于沟通。项目未配置或无法访问时，应明确报告，不以本地总结冒充看板更新。

每次开发前查找或创建 Issue，写明目标、范围、验收条件、依赖、相关文档。以 Issue 编号关联分支、commit、PR、测试和交付；完成后更新原 Issue 与 Project 字段，并回读确认。重要发现创建或关联 Research/Finding Issue；影响其他任务时建立或更新 GitHub 原生 blocked-by 依赖，并在 Issue 中说明依赖范围。决策 Issue 写明待决策角色、选项、影响和证据；Agent 不得替代授权决策者关闭业务决策。阻塞任务标 Blocked，说明原因、解除条件和依赖；不虚构负责人。

工作状态与验收状态相互独立。Done 仅表示所述工作范围完成；Technical Verified 需要可追溯的具体测试、版本和结果；Business Accepted 仅由有权限的业务负责人确认并记录证据。Issue 关闭、PR 合并或测试通过均不自动构成业务验收。T05 目前仅最小合成证据结构，T09 不可仅凭旧版回归标为完整通过；真实 Excel 和试点须分别具备授权及工厂确认。不得伪造证据、扩大验收范围或将合成测试写成工业验证。

禁止将真实企业资料、凭据、数据库、运行产物或快照加入 Git，除非明确授权并逐项复核。保留既有快照和验证产物。默认拒绝的 .gitignore 采用显式放行：先审查内容与敏感性，再调整允许列表并审查 staged diff；不使用 git add -f 绕过。未经确认不得改远端权限、可见性或邀请成员。遵循现有 D0/D1 规范，不把此规则视为业务实施许可。

## 操作与回读

使用 `gh issue view <编号> -R Stone441/chemai-rd-platform` 阅读原任务；`gh project item-list 1 --owner Stone441 --limit 100 --format json` 回读看板。使用 `gh project field-list 1 --owner Stone441 --format json` 获取实时字段 ID 和选项，使用 `gh project item-edit` 更新对应条目。不要假定 Issue 正文中的状态会自动同步字段；实际状态以 Project 字段为准。遇到认证、权限或同步失败时保留 Issue 评论或本地记录并报告未同步，恢复后回读。

新建仓库 Issue 会通过 Project 的自动添加规则进入看板；必须检查确实添加成功并设置字段。禁止仅凭提交或 PR 自动设置业务验收。项目默认的自动关闭 Issue 规则已关闭，历史技术完成项在该规则关闭前可能自动关闭；重开、关闭或决策须按实际证据与授权判断。
