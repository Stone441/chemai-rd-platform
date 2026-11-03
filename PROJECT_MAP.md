# ChemAI 项目地图

从 [README](README.md) 了解产品；从 [Project 实时看板](https://github.com/users/Stone441/projects/1) 查看任务和当前状态。本文是导航及路线提案，不替代看板状态或正式验收。

```mermaid
flowchart TD
    P[产品主线：目标 → 假设 → 建议 → 实验 → 反馈] --> M[合成闭环 MVP 提案]
    D[数据主线：身份、记录、检测、证据和版本] --> M
    A[AI 主线：LLM 与小样本预测／优化候选] --> M
    M --> V[对照设计：工程师 + 通用 LLM]
    F[工厂主线：授权、业务规则、环境及审核] --> R[批准后的真实验证]
    V --> R
    D --> R
```

## 导航

| 想了解 | 入口 |
|---|---|
| 用户、场景、目标闭环与证据边界 | [产品定位](PRODUCT_POSITIONING.md) |
| 三条主线、阶段与并行 MVP、评价方案 | [产品与技术路线](PRODUCT_ROADMAP.md) |
| 原始 PoC 用法、探针和技术参考 | [旧版 PoC 技术说明](POC_TECHNICAL.md) |
| 团队协作与 Agent 规则 | [团队指南](TEAM_GUIDE.md)、[AGENTS.md](AGENTS.md) |
| 当前任务、阻塞、决策、验收 | [GitHub Project](https://github.com/users/Stone441/projects/1)；[D1 总览](https://github.com/Stone441/chemai-rd-platform/issues/35)、[T10](https://github.com/Stone441/chemai-rd-platform/issues/15)、[T11](https://github.com/Stone441/chemai-rd-platform/issues/16) |
| 上位技术基线与证据 | [D0 决策](https://drive.google.com/file/d/1AqkAfOiksdf53acKUphA16zmNxwKid3c/view)、[D1 规范](https://drive.google.com/file/d/1wSU8_LNpMddHBUXWuynN1S-kO6PVcwlz/view)、[任务验收](https://drive.google.com/file/d/1jhteunMVE1Dz2UaXIXWK5TvoaO5KP9ie/view)、[工厂确认清单](https://drive.google.com/file/d/1pbsiUIgswY4eZ8FbbCwffXGRW1776W5P/view)、[第一阶段记录](https://drive.google.com/file/d/10yEYKRilcYB6DaQzq8sCWBea0QBhr9iG/view) |

D0-T 是技术基线，不是工厂业务批准；新路线是待团队审阅的工作顺序提案，不修改既定验收或任务状态。D2–D5 的现有项目项为后续路线占位，详细范围仍需确认。
