# 01. System Architecture & Core Module Specification (M1–M8)

**English** | **[简体中文](../zh/01_architecture_modules.md)**

> **Purpose of This Document:** Explains the business role, UI interaction, inputs/outputs, and safety guardrails of modules **M1–M8**. Database table definitions live in [`02_database_schema.md`](02_database_schema.md); development phasing and acceptance gates live in [`03_mvp_roadmap.md`](03_mvp_roadmap.md).

## 1. End-to-End 4-Swimlane Workflow

![End-to-End 4-Swimlane Workflow](../assets/02_swimlane_workflow_en.drawio.png)

## 2. Two Distinct R&D Entry Paths

| Entry Path | Required Inputs | Optional Inputs | First System Output |
| :--- | :--- | :--- | :--- |
| **Entry A: Benchmark Replication** (No internal baseline) | Performance targets, **third-party lab analysis report & spectra (FTIR/NMR/GC-MS)**, raw material & equipment limits | Competitor TDS / MSDS, physical observations | AI cross-checked composition hypotheses, candidate material system, starting formula & prep route, key questions to verify |
| **Entry B: Formulation Optimization** (With baseline) | Performance targets & adjustment bounds, **baseline formula, actual process steps, historical test results** | Raw material lot COA, historical failure logs | Targeted formula/process adjustments relative to baseline with cited rationale and expected direction |

## 3. Module Specifications (M1–M8)

### M1 — Project & Target Constraint Management
* **Role:** Locks the R&D entry path, evaluation methods, and hard engineering constraints.
* **Rules:** Metrics are tagged as `must_have`, `primary_goal`, or `observe_only`, linked to specific versioned test methods. Constraint edits create new versions; unknown values remain blank (never auto-filled by AI).

### M2 — Data Ingestion, AI Cross-Check & Side-by-Side Verification UI
* **Role:** Converts web forms, standard templates, and unstructured PDFs/images (lab analysis reports, spectra, TDS/MSDS, COA) into verified structured data.
* **Key Capability — AI Cross-Check on Lab Analysis Reports:** Third-party lab reports often contain rough inferences with occasional inconsistencies (e.g., total percentages contradicting each other, functional groups conflicting with physical appearance/application system, or emulsifiers misidentified as actives). M2-B runs a multimodal LLM sanity check to flag obvious anomalies for engineer review before starting experiments.
* **UI Layout (Side-by-Side Verification Page):**
  * **Left pane:** Displays the original PDF or spectrum image. *(MVP renders full preview; Phase 2 adds click-to-highlight bounding boxes.)*
  * **Right pane:** Displays AI pre-filled structured fields and yellow-highlighted anomaly/ambiguity flags for 30-second human confirmation.
* **Guardrails:** Confirming OCR accuracy does not mean confirming chemical truth. Unverified critical numbers cannot enter locked execution plans.

### M3 — Hybrid Evidence Retrieval
* **Role:** Supplies traceable, permission-filtered context to M4.
* **Scope:** Queries internal structured runs via SQL and uploaded project documents via RAG. *(MVP restricts RAG to internal runs + uploaded project docs; external public papers/patents move to Phase 2.)*
* **Guardrails:** Strictly filtered by `tenant_id` on the backend; every retrieved snippet carries source ID, version, and page/run reference.

### M4 — LLM Agent Analysis & Plan Generation
* **Role:** Executes a deterministic 3-step pipeline using off-the-shelf multimodal LLMs:
  1. **Step A (Understand Project):** Summarizes known facts, conflicts, missing inputs, and retrieval queries.
  2. **Step B (Analyze Evidence):** Weighs internal runs, lab analysis reports, M2-B anomaly flags, and constraints.
  3. **Step C (Generate Plan Cards):** Outputs 2 candidate plans (configurable) strictly conforming to a 9-field JSON schema (`objective`, `baseline_experiment_id`, `formulation`, `process_steps`, `changes`, `application_and_tests`, `evidence`, `hypotheses_and_unknowns`, `expected_direction`).
* **Guardrails:** Without a validated quantitative ML model, M4 only states expected improvement directions and trade-offs—never fabricated precision values or success probabilities.

### M5 — Deterministic Rule Validation Engine
* **Role:** Hard anti-hallucination gate executed purely in deterministic code (never trusting LLM self-checks).
* **Checks:** Required schema/units, raw material existence & dosage bounds, **quantity basis consistency** (strictly separating as-supplied mass, active mass, wt%, and PHR), process/equipment limits, citation ID existence & tenant access, and blocking vs. non-blocking unknowns.
* **Circuit Breaker:** Returns field-level error lists to M4 for auto-revision up to **2 retries max**, then escalates to a human engineer.

### M6 — Engineer Review & Version Lock (`Spec`)
* **Role:** Final human sign-off on chemical safety and lab feasibility.
* **State Machine:** `draft` → `validation_failed / pending_review` → `confirmed_locked (Spec)` → `archived`.
* **Guardrails:** Plans with unresolved blockers cannot be locked. Locked specs are immutable; any edit creates a new version.

### M7 — Actual Lab Execution Logging (`Run`)
* **Role:** Low-friction recording of the two-tier workflow (`Additive Prep` → `Application Testing` → `Test Results`).
* **UX:** 1-click copy from locked `Spec` to create an actual run draft (edit only deviations); 1-click reference to a reusable `Base Coating Masterbatch` template.
* **Guardrails:** Failed/aborted runs are preserved with anomaly notes; true measured `0` is strictly separated from `not_tested`.

### M8 — Diff Calculation & Iteration Review
* **Role:** Evaluates round outcomes and drives next-round decisions (`continue`, `retest`, or `archive`).
* **Mechanism:** Deterministic code first checks method/condition comparability and computes exact deltas (flagging non-comparable conditions); LLM then evaluates which hypotheses held and recommends next steps.
