# ChemAI 系统地图｜现在的数据怎样流动

[返回项目首页](../../README.md) · [产品定位](../product/positioning.md) · [产品路线](../product/roadmap.md) · [原 PoC 技术说明](../technical/POC_TECHNICAL.md) · [GitHub Project](https://github.com/users/Stone441/projects/1)

这张地图主要描述代码中现有的 Gate 2 和 D1 两条**独立、合成验证**的数据路径。另有与它们隔离的[合成实验优化演示](../product/synthetic_optimization_mvp.md)，使用模拟审核与反馈，不是已部署的工业系统或真实实验闭环。图中实线仅表示当前代码路径；未来连接单独画在下方。

## 一眼看懂现状

```mermaid
flowchart LR
    subgraph G["现有 Gate 2：六表 PoC（合成验证）"]
        G1["六张 CSV"] --> G2["读取、校验、单位归一"]
        G2 --> G3["GEMD 对象图及 JSON"]
        G3 --> G4["图回读、计划特征表"]
        G2 --> G5["质量报告"]
        G4 --> G6["独立模型检查与拟合接口"]
    end
    subgraph D["现有 D1：SQLite 基础（合成验证）"]
        D1["Python API 写入原料、来源及候选"] --> D2["SQLite：版本、证据、审核和映射"]
        D2 --> D3["批准别名当前或历史查询"]
        D2 --> D4["SQLite 备份与恢复"]
    end
```

**两块之间目前没有连线**：Gate 2 不查询 D1 的批准原料或别名，D1 也不读取六张 CSV、生成 Gate 2 的 GEMD 图或训练模型。图中的模型检查与拟合是独立 Python 接口；`run_gate2.py` 只输出质量报告、GEMD JSON 和特征 CSV，不自动训练模型。

## Gate 2：六张 CSV 到 GEMD 和特征

### 输入字段与关系

| 文件 | 关键字段 / 标识 | 作用与现有关系 |
|---|---|---|
| `sources.csv` | `source_id`, `kind`, `reference`, `notes` | 来源元信息；供批次和测量引用。`kind` 可为 `SYNTHETIC` 或 `REAL`，标为 REAL **不构成使用授权**。 |
| `materials.csv` | `material_id`, `name`, `notes` | 原料名称表；供配料行引用，不含 D1 的供方、修订、审核和别名身份模型。 |
| `batches.csv` | `batch_id`, `recipe_family`, `replicate_group`, `status`, `source_id`, `failure_reason` | 一个批次及其分组、状态和来源；失败须记录原因。 |
| `ingredients.csv` | `(batch_id, material_id)`, `raw_lot_id`, `planned_fraction`, `fraction_unit`, `actual_amount`, `actual_unit` | 每批每种原料一行，引用 batch 和 material；记录计划质量分数及可选实际用量。 |
| `steps.csv` | `(batch_id, step_order)`, `step_name`, 计划与实际温度/时长及单位 | 引用 batch；记录有序步骤参数。 |
| `measurements.csv` | `measurement_id`, `batch_id`, `property_name`, `value`, `unit`, `method`, 测试温度、`missing_reason`, `source_id` | 引用 batch 和 source；结果值与缺失原因二选一。 |

以上是主要字段，完整列及必填规则见 [数据读取与校验代码](../../src/chem_ai_poc/data_layer.py) 和 [Gate 2 测试](../../tests/test_gate2.py)。关系按代码校验的引用绘制，箭头表示“引用”，不是数据库外键。

```mermaid
flowchart LR
    B["batches.csv<br/>batch_id, source_id"] -->|source_id| S["sources.csv<br/>source_id"]
    I["ingredients.csv<br/>batch_id, material_id"] -->|batch_id| B
    I -->|material_id| M["materials.csv<br/>material_id"]
    T["steps.csv<br/>batch_id, step_order"] -->|batch_id| B
    Q["measurements.csv<br/>batch_id, source_id"] -->|batch_id| B
    Q -->|source_id| S
```

### 处理和输出

```mermaid
flowchart LR
    A["六张 CSV"] --> B["严格表头、引用、键、状态和单位校验"]
    B -->|"通过"| C["to_gemd：每批建立 Spec / Run 图"]
    B --> R["quality_report.json：错误和警告"]
    C --> D["gemd_graph.json：序列化"]
    D --> E["回读对象图并验证关联"]
    E --> F["features.csv：计划配料和计划工艺特征及目标"]
    F --> H["单独调用 checked_split / fit_checked_baselines"]
```

- `run_gate2.py` 要求指定输入目录、目标和新输出目录；成功时产生 `quality_report.json`、`gemd_graph.json`、`features.csv`。结构或转换失败会记录失败报告；同名输出已存在时拒绝覆盖。
- GEMD 投影当前为**每个 batch 一个 ProcessSpec/ProcessRun**，多行步骤被编码为该过程的参数，不是逐步骤的完整工艺图；仅有实际 lot 标识时建立对应原料 MaterialRun。图能往返不证明真实工艺语义。
- 特征仅使用 IngredientSpec 的**计划质量分数**和 ProcessSpec 的**计划温度/时长**；目标来自关联的 MeasurementRun。实际用量、实际工艺和检测条件不作为预测特征。目标单位、方法、测试温度签名保存在返回 DataFrame 的属性里，CSV 不携带这些属性；建模应从对象图重新构造。`checked_split` 有分组、缺失、范围及数量等防护，数字阈值只是运行门槛，不是统计有效性。
- 局限包括严格英文列名、窄单位白名单、计划质量分数按批次求和、`(batch_id, material_id)` 唯一导致同批同料多次投料无法分别表达；未知列/单位拒绝，不支持完整工序、原料身份审批或可靠真实数据权限控制。详情见 [GEMD 映射](../../src/chem_ai_poc/gate2_gemd.py)、[入口](../../run_gate2.py) 和 [Gate 2 本机验证](https://drive.google.com/file/d/14ySjAjzyG7OgnToEcd_Dhr9Mr5-jhIEw/view)。

## D1：原料、证据和审核的 SQLite 关系

以下实体与关系是当前 [schema](../../src/chem_ai_poc/d1/schema.py) 和 [服务 API](../../src/chem_ai_poc/d1/service.py) 中已实现、以合成数据测试的范围。`schema_migration` 管理初始化迁移；`id_registry` 防止实体 ID 重复。每个库一个 organization；site 和 `scope_key` 约束数据归属，并非认证或访问控制。

```mermaid
flowchart TD
    O["organization / site<br/>归属和范围"] --> S["supplier<br/>供应商"]
    O --> M["material<br/>原料"]
    S -->|"可选关联"| M
    M --> R["material_revision<br/>原料修订"]
    R --> A["material_approval<br/>修订批准"]
    R --> L["material_lot<br/>批次"]
    M --> X["external_identifier<br/>外部编号"]
    O --> SD["source_document<br/>SYNTHETIC 字节 + SHA-256"]
    SD --> SL["source_locator<br/>位置字符串"]
    SL --> A
    M --> C["alias_candidate<br/>别名候选"]
    SL --> C
    C --> Q["review_decision<br/>approve / reject / revoke"]
    SL --> Q
    Q --> AM["alias_mapping<br/>批准后生效或撤销"]
    M --> AM
```

| 组成 | 当前能力与边界 |
|---|---|
| 原料与修订 | `supplier`、`material`、`material_revision`、`material_approval`、`material_lot` 和 `external_identifier` 分开；内部 ID 为 UUID，同名不会自动合并，后续修订引用前一版。修订须通过带证据、actor 和理由的批准后，相关 lot 或外部编号才可登记。 |
| 来源与位置 | `source_document` 将 **SYNTHETIC** 字节以 SQLite BLOB 保存并计算 SHA-256；`source_locator` 仅保存由调用者提供的位置字符串。写入/审核时可校验来源 hash；它不解析 Excel、验证单元格内容、提供文件权限或完整原件恢复。 |
| 候选与审核 | `alias_candidate` **由调用者显式创建**并指向待选 material 和 locator；没有自动相似匹配。`review_decision` 记录 approve、reject、revoke；批准决策和 `alias_mapping` 在同一事务写入，未审核不会产生批准映射。 |
| 历史与备份 | 撤销追加 decision 并关闭当前 mapping；`approved_aliases(as_of=...)` 可按带时区时间查看历史。SQLite backup API 备份到新路径并检查完整性，恢复不覆盖目标；不是完整企业级灾备。 |
| 可信边界 | actor 只是自报文本，未验证真实身份；org/site 约束数据一致性，**不是**身份认证或安全隔离。字典/单位版本、生产文件管理、多证据关系、真实单元格定位尚未实现。 |

### 具体合成记录：从原料到批准别名

以下名称与内容完全虚构，步骤对应当前 API 和 [D1 合成测试](../../tests/test_d1_foundation.py)，用于解释数据关系，不是工厂审核记录。

1. 新建一个仅供合成测试的组织库；调用 `add_source` 写入 `b'SYNTHETIC source bytes'`，产生带 SHA-256 的 `source_document`。调用 `add_locator(source_id, 'Sheet1!A2')` 记录位置字符串；系统**不会打开表格核实 A2**。
2. 建立虚构供应商 `SYN Supplier` 和原料 `SYN Resin A`（`material`），添加 `revision_no=1`、规格为 `SYN spec` 的 `material_revision`。这是显式创建的原料记录，**不是系统从文件自动提取的候选**。
3. 调用 `approve_revision(revision_id, locator_id, 'SYN reviewer', 'SYN checked')` 记录修订批准；如需可为已批准修订登记 lot，或为该原料登记外部编号。actor 是自报字符串。
4. 将虚构别名 `SYN Alias A`、来源系统 `SYN ERP`、上下文及目标 `material_id` 和 locator 交给 `add_candidate`，写入 `alias_candidate`。此时还没有批准别名映射；系统没有自动发现候选。
5. 人工调用 `decide(candidate_id, 'approve', locator_id, actor, reason)`；校验来源 hash、作用域、批准修订与约束后，在一个事务中写入 `review_decision` 和 `alias_mapping`。`approved_aliases()` 可查当前映射；撤销后可通过 `as_of` 查询过去映射。
6. **当前流程在 D1 的批准映射查询处结束**。它不会自动更新 Gate 2 的 `materials.csv`、解析 Excel、形成实验记录、投影到 GEMD 或产生下一轮实验建议。

## Gate 2 与 D1：为何并存，缺哪座桥

| 比较 | Gate 2 六表路径 | D1 SQLite 路径 |
|---|---|---|
| 起源与目的 | 早期验证合成数据导入、GEMD 和特征转换 | D0-T 之后实现的原料身份、证据与人工审核基础 |
| 输入与权威 | CSV 行及其 ID，校验后在内存使用 | Python API 操作单企业 SQLite，UUID 与约束维护原料及审批 |
| 已有输出 | 质量报告、有限 GEMD 图、计划特征表；模型拟合需单独调用 | 原料、修订、来源、审核与已批准别名查询；数据库备份/恢复 |
| 主要缺口 | 无 D1 身份、人工审核或版本语义；多步骤 GEMD 未完整表达 | 无 CSV/Excel 导入、实验事实、GEMD 投影、特征或模型接口 |
| 工业边界 | 六表与方法均只在合成范围验证 | 仅合成样本；来源、定位、认证、安全、完整 D1 均未就绪 |

两条实现保留各自的验证历史：D0-T 决定 D1 用 SQLite 管理候选、版本和审批，GEMD 是后续版本化投影；未规定现有六表可直接升级成工厂事实。**当前没有 D1 到 Gate 2 的集成适配器或身份映射**，也没有用 D1 映射改写既有数据的代码。具体迁移必须保留来源、标明无法还原的 lot/步骤/方法版本并拒绝不可逆推断，不能自动把旧样例升格为批准事实。

## 下一步连接：设计 / 尚未开始

下图全部为**设计或待验证的未来连接**，不是当前已经具备的系统。D1 原料/术语录入的中文模板和解析在规范中设计；D2/D3 具体分工待团队确认。真实输入、外部 LLM 和工厂试点分别需要授权及准入。

```mermaid
flowchart LR
    X["中文 Excel：模板与解析<br/>D1 T06 待实施"] -.-> C["候选、校验和来源定位<br/>T05-T07 待补全"]
    C -.-> A["D1 人工审核及批准主数据"]
    A -.-> E["实验计划 / 实际 / 检测事实<br/>D2/D3 设计中"]
    E -.-> G["版本化 GEMD 完整工序投影<br/>待实施与验证"]
    G -.-> F["可复查的特征与目标<br/>待定义"]
    F -.-> M["实验历史与反馈 → 候选优化模型<br/>待设计与验证"]
    M -.-> H["工程师审核、执行、反馈<br/>产品闭环待实现"]
    H -.-> E
```

建议先以合成数据明确最小实验与检测信息、候选审核及失败记录，再研究如何对接 D1；不能用此提案更改 [D0 技术决策](https://drive.google.com/file/d/1AqkAfOiksdf53acKUphA16zmNxwKid3c/view)、[D1 规范](https://drive.google.com/file/d/1wSU8_LNpMddHBUXWuynN1S-kO6PVcwlz/view)与[原任务验收](https://drive.google.com/file/d/1jhteunMVE1Dz2UaXIXWK5TvoaO5KP9ie/view)。具体状态以 [D1 第一阶段记录](https://drive.google.com/file/d/10yEYKRilcYB6DaQzq8sCWBea0QBhr9iG/view)和项目看板为准；历史记录的 41 passed、0 skipped 是合成软件测试，不代表工业验证。
