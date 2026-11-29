# 02. Core Database Design Specification (ER Diagram & 12 Core Tables)

**English** | **[简体中文](../zh/02_database_schema.md)**

> **Purpose of This Document:** Single source of truth for backend PostgreSQL schema design. Models the coating additive two-tier hierarchy (`Additive Prep → Base Coating Application → Testing`) using **6 Shared Enterprise Asset Tables + 6 Project Workflow Tables**, strictly separating plans (`Spec`) from lab actuals (`Run`).

## 1. Entity-Relationship (ER) Diagram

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

> **Global Standard Columns (All Tables):** `id` (UUID), `tenant_id` (enforced on all queries/RAG), `is_demo` (isolates demo vs. real data), `created_by`, `created_at`, `updated_at`.

## 2. Module A: Shared Enterprise Asset Libraries (6 Tables)

1. **`materials` (Raw Material Master):** Unique on `(name, grade, supplier)`. Stores `material_code`, `role_labels` (JSONB/Array, e.g., `["defoamer_active", "silicone"]`), `physical_form`, `active_content_pct` (NULL if unknown), `solid_content_pct`, `density_g_cm3`, `unit_price_cny_kg`, `cas_number`, `smiles` (reserved for V3 featurization).
2. **`material_spec_properties` (Structured Spec KV Table):** Replaces free-text spec boxes. Columns: `material_id`, `property_name` (e.g., `kinematic_viscosity`, `hlb_value`, `particle_d50`), `value_type` (`exact`/`range`/`text`), `val_numeric`, `val_min`, `val_max`, `unit`, `test_condition` (e.g., `25°C`), `evidence_type` (`supplier_tds`/`coa`/`internal_test`), `source_doc_id`.
3. **`material_lots` (Raw Material Lots):** `material_id`, `lot_number`, `coa_overrides` (JSONB), `received_date`.
4. **`benchmark_samples` (Competitor Benchmark Library):** `sample_code`, `brand`, `grade`, `lot`, `sample_source_note`, `observed_facts`, `lab_analysis_summary` (JSONB extracted from third-party lab report), `ai_crosscheck_flags` (JSONB storing AI anomaly flags & engineer review status).
5. **`documents_and_evidence` (Files & Verified Evidence Store):** `file_url`, `file_hash` (SHA-256), `doc_type` (`lab_analysis_report`/`spectrum_image`/`tds`/`sds`/`coa`/`patent_paper`), `linked_entity_type`, `linked_entity_id`, `page_or_bbox` (JSONB), `raw_text`, `structured_payload` (JSONB), `ai_anomaly_notes` (JSONB), `review_status` (`pending_review`/`confirmed`/`rejected`), `evidence_tier` (`enterprise_actual`/`lab_report_inference`/`supplier_claim`/`literature`/`ai_hypothesis`).
6. **`base_coating_templates` & `test_methods`:**
   * `base_coating_templates`: Reusable standard base coating masterbatch formulas & prep steps (eliminates re-typing 7 base coating rows per test).
   * `test_methods`: Unique on `(method_name, version_date)`. Includes `metric_name`, `target_object_type`, `procedure_and_conditions`, `unit`, `repeat_rule`, `is_active`. Historical results bind permanently to the method version used.

## 3. Module B: Project Workflow Tables (6 Tables)

7. **`projects` & `project_targets_constraints`:** `entry_path` (`benchmark_replication`/`formulation_optimization`), `baseline_run_id`, `benchmark_sample_id`, `status`; versioned target metrics (`priority`, `operator`, `target_value`, `unit`, `test_method_id`) and adjustable factor bounds (`min_val`, `max_val`, `unit_basis`, `coupled_rule`).
8. **`formulation_plans` (`Spec`):** `project_id`, `round_no`, `plan_version`, `status` (`draft`/`validation_failed`/`pending_review`/`confirmed_locked`/`archived`), `plan_card_json` (9-field schema), `validation_report` (M5 output, retries ≤ 2), `approved_by`, `approved_at`.
9. **`synthesis_runs` + `run_ingredients` + `run_process_steps` (`Run`):** Additive preparation runs linked to `source_plan_id`. `run_ingredients` supports multi-step split additions of the same material and requires explicit `quantity_basis` (`as_supplied_mass_g`/`active_mass_g`/`wt_pct`/`phr`).
10. **`application_runs` (`Run`):** References `base_coating_template_id` + `additive_source_type` (`self_synthesis`/`benchmark`/`blank`) + `additive_source_id` + `dosage_value` + `dosage_basis` + `custom_adjustments_json`.
11. **`measurement_results`:** Links `measured_object_type`/`id` + `test_method_id` + `repeat_no` + `result_status` (`measured`/`below_detection`/`over_range`/`not_tested`) + `numeric_value` + `text_grade_value` + `raw_reading_note`.
12. **`iteration_reviews` (M8):** `project_id`, `round_no`, `compared_run_ids`, `programmatic_diff_json`, `ai_analysis_json`, `model_config_snapshot`, `engineer_decision` (`continue`/`retest`/`archive`).
