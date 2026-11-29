# 04. Industry Benchmark Summary: Citrine Informatics

**English** | **[简体中文完整调研报告](../zh/04_citrine_research_report.md)**

> **Purpose of This Document:** A concise English executive summary of our deep technical teardown of [Citrine Informatics](https://citrine.io/)—the global leader in materials & chemicals AI—explaining which architectural ideas we adopt in Phase 1 and which quantitative ML engines we reserve for Phase 3.

## 1. Why Citrine Is Our Key Benchmark
Citrine Informatics serves 10 of the top 20 global specialty chemical companies across polymers, coatings, adhesives, and formulations. Their platform solves three structural challenges unique to chemical R&D:
1. **Small, noisy, multi-step experimental data** (often 20–200 runs per project, not millions of rows).
2. **Mixture-of-Mixtures hierarchy** (raw materials → intermediate masterbatches/additives → final coating formulations → multi-condition tests).
3. **Extrapolation under hard constraints** (finding new formulations outside training clusters while obeying mass balance, dosage limits, and cost/regulatory ceilings).

## 2. Core Architectural Ideas Adopted in Our Platform

| Citrine Concept | How It Works at Citrine | How We Adapt It for Coating Additives |
| :--- | :--- | :--- |
| **GEMD (`Template` / `Spec` / `Run`)** | Directed Acyclic Graph (DAG) separating planned specs from actual lab runs and linking multi-step processes | Directly adopted in our **12-table PostgreSQL schema**: `formulation_plans` (`Spec`) strictly separated from `synthesis_runs` & `application_runs` (`Run`), with reusable `base_coating_templates` |
| **Structured Material Properties & Role Labels** | `LabelFractionsPredictor` & `MeanPropertyPredictor` enable zero-shot raw material substitution | Adopted in `materials` (`role_labels`, active/solid %) + `material_spec_properties` (structured KV specs) so both rule engines and future ML can compute weighted features |
| **Citrine Omni (Agentic Document Ingestion)** | Multimodal AI agents extract supplier TDS PDFs with human-in-the-loop verification | Adopted in **M2-B + Side-by-Side Verification UI**, extended specifically for **third-party lab analysis report cross-checking** |
| **Citrine Catalyst (LLM Workflow Assistant)** | LLM interface guiding experimental design inside tenant-isolated boundaries | Our **Phase 1–2 core engine** (M3/M4/M5): LLM chemical reasoning paired with deterministic rule validation for zero-data cold start |
| **Lolo Random Forests + Recalibrated UQ + FUELS** | Uncertainty-quantified random forests (`Jackknife-after-Bootstrap` + OOB recalibration) driving Bayesian multi-objective optimization (`MEI` / `LI`) | **Reserved for Phase 3**: Once a coating additive system accumulates 50–100+ comparable runs, we plug Lolo/UQ + Bayesian optimization in as an Agent Tool |
