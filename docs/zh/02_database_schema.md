# 02. 核心数据库设计规范（ER 关系与 12 张核心表字段清单）

**[English](../en/02_database_schema.md)** | **简体中文**

> **本文档职责**：后端数据库建表与数据契约的唯一规范。围绕涂料助剂“**助剂本体制备 → 基础涂料应用制样 → 性能测试**”两级混合工艺，采用“**6 张企业级共享资产表 + 6 张项目级闭环工作流表**”分离设计，严格解耦计划（`Spec`）与实测（`Run`）。

## 一、 数据库实体关系图（ER Diagram）

```mermaid
erDiagram
    TENANTS ||--o{ MATERIALS : owns
    TENANTS ||--o{ BENCHMARK_SAMPLES : owns
    TENANTS ||--o{ BASE_COATING_TEMPLATES : owns
    TENANTS ||--o{ TEST_METHODS : owns
    TENANTS ||--o{ PROJECTS : owns

    MATERIALS ||--o{ MATERIAL_SPEC_PROPERTIES : has_specs
    MATERIALS ||--o{ MATERIAL_LOTS : has_lots
    DOCUMENTS_AND_EVIDENCE }o--o| MATERIALS : supports
    DOCUMENTS_AND_EVIDENCE }o--o| BENCHMARK_SAMPLES : supports

    PROJECTS ||--o{ PROJECT_TARGETS_CONSTRAINTS : defines
    PROJECTS ||--o{ FORMULATION_PLANS : generates
    FORMULATION_PLANS ||--o{ SYNTHESIS_RUNS : executes_as
    SYNTHESIS_RUNS ||--o{ RUN_INGREDIENTS : consumes
    SYNTHESIS_RUNS ||--o{ RUN_PROCESS_STEPS : follows
    MATERIAL_LOTS ||--o{ RUN_INGREDIENTS : used_in

    BASE_COATING_TEMPLATES ||--o{ APPLICATION_RUNS : uses_base
    SYNTHESIS_RUNS ||--o{ APPLICATION_RUNS : tested_in
    BENCHMARK_SAMPLES ||--o{ APPLICATION_RUNS : benchmarked_in

    TEST_METHODS ||--o{ MEASUREMENT_RESULTS : measures_by
    SYNTHESIS_RUNS ||--o{ MEASUREMENT_RESULTS : measured_as_neat
    APPLICATION_RUNS ||--o{ MEASUREMENT_RESULTS : measured_as_app
    BENCHMARK_SAMPLES ||--o{ MEASUREMENT_RESULTS : measured_as_ref

    PROJECTS ||--o{ ITERATION_REVIEWS : logs_round
```

> **全局通用字段（所有表强制包含）**：`id` (UUID)、`tenant_id` (企业租户隔离 ID)、`is_demo` (隔离教学示例与正式实测)、`created_by`、`created_at`、`updated_at`。

## 二、 模块 A：企业级共享资产库（6 张表）

1. **`materials`（原料主档表）**：按 `(name, grade, supplier)` 联合唯一，包含 `material_code`、`role_labels`（功能角色标签）、`physical_form`、`active_content_pct`（有效成分 %，未知存 `NULL`）、`solid_content_pct`（固含量 %）、`density_g_cm3`、`unit_price_cny_kg`、`cas_number`、`smiles`（预留 V3 特征化）。
2. **`material_spec_properties`（原料结构化规格子表）**：将原单文本框规格拆解为标准 KV 记录：`material_id`、`property_name`（如运动黏度、HLB 值、粒径 $D_{50}$）、`value_type`（`exact`/`range`/`text`）、`val_numeric`、`val_min`/`val_max`、`unit`、`test_condition`、`evidence_type`（`supplier_tds`/`coa`/`internal_test`）、`source_doc_id`。
3. **`material_lots`（原料来料批次表）**：`material_id`、`lot_number`、`coa_overrides`（JSONB）、`received_date`。
4. **`benchmark_samples`（对标竞品库）**：`sample_code`、`brand`/`grade`/`lot`、`sample_source_note`、`observed_facts`、`lab_analysis_summary`（第三方检测中心解析报告推测组成）、`ai_crosscheck_flags`（AI 双重核验异常提示与确认状态）。
5. **`documents_and_evidence`（文档原件与证据切片库）**：`file_url`/`file_hash`、`doc_type`（`lab_analysis_report`/`spectrum_image`/`tds`/`sds`/`coa`/`patent_paper`）、`linked_entity_type`/`id`、`page_or_bbox`、`raw_text`、`structured_payload`、`ai_anomaly_notes`、`review_status`（`pending_review`/`confirmed`/`rejected`）、`evidence_tier`（`enterprise_actual`/`lab_report_inference`/`supplier_claim`/`literature`/`ai_hypothesis`）。
6. **`base_coating_templates`（基础应用体系/母批库） & `test_methods`（测试方法版本库）**：母批库实现应用测试一键复用；方法库按 `(method_name, version_date)` 唯一建档，历史测试结果强绑定当时的方法版本。

## 三、 模块 B：项目级闭环工作流库（6 张表）

7. **`projects` & `project_targets_constraints`**：项目路径（`benchmark_replication`/`formulation_optimization`）、基准关联及版本化目标与调整约束（含联动约束 `coupled_rule`）。
8. **`formulation_plans`（方案版本表 `Spec`）**：`project_id`/`round_no`、`plan_version`、`status`（`draft`/`validation_failed`/`pending_review`/`confirmed_locked`/`archived`）、`plan_card_json`（9 字段方案卡）、`validation_report`（M5 校验输出，自动重试 $\le 2$ 次）、`approved_by`/`approved_at`。
9. **`synthesis_runs` + `run_ingredients` + `run_process_steps`（助剂真实制备 `Run`）**：强关联已锁定的 `source_plan_id`；`run_ingredients` 支持同一原料多步骤分次投料并强制填写 `quantity_basis`（`as_supplied_mass_g`/`active_mass_g`/`wt_pct`/`phr`）。
10. **`application_runs`（真实应用制样 `Run`）**：一键引用 `base_coating_template_id` + 助剂来源（`self_synthesis`/`benchmark`/`blank`）+ 添加量与口径。
11. **`measurement_results`（测试结果表）**：关联被测对象、方法版本与重复序号，通过 `result_status`（`measured`/`below_detection`/`over_range`/`not_tested`）严格区分真实 `0` 值与未测。
12. **`iteration_reviews`（M8 轮次复盘与快照表）**：记录程序计算的可比差值、AI 假设评估结论、模型配置与输入快照哈希及工程师决策（`continue`/`retest`/`archive`）。
