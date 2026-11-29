# ChemAI R&D Platform — Coating Additive AI R&D System

**English** | **[简体中文](README.zh-CN.md)**

> An AI-assisted R&D platform purpose-built for **coating additives** (defoamers, dispersants, wetting & leveling agents). It combines LLM-based chemical reasoning and anomaly cross-checking, deterministic engineering rule validation, and a structured two-tier materials database to turn benchmark replication and formulation optimization into a traceable, reusable enterprise loop.

## 1. System Overview (Preview Directly on GitHub)

![Coating Additive AI System Overview](docs/assets/01_system_overview_en.svg)

*Need to edit the diagram? Download [`docs/assets/architecture_en.drawio`](docs/assets/architecture_en.drawio) (English) or [`docs/assets/architecture_zh.drawio`](docs/assets/architecture_zh.drawio) (Chinese) and open it in [Draw.io](https://app.diagrams.net/).*

## 2. How the Platform Works

Coating additive development follows a **two-tier mixture hierarchy**: first synthesizing/blending the additive itself (`Additive Prep`), then dosing it into a base coating (`Application Testing`), and finally measuring neat and film performance (`Test Results`).

The platform supports **two distinct entry paths (choose one per project)**:
* **Entry A — Benchmark Replication (No Existing Formula):** Start with performance targets, a **third-party lab analysis report & spectra (required)**, and raw material/equipment limits (competitor TDS/MSDS optional). Our AI first performs a **cross-check** on the lab report to flag obvious chemical or ratio anomalies before generating candidate starting formulations.
* **Entry B — Formulation Optimization (With Historical Baseline):** Start with performance targets, a baseline formula, actual process steps, historical test results, and allowed adjustment bounds to generate targeted next-round experiments.

## 3. Repository Map (Single Source of Truth)

Every file has one clear purpose—no duplicate MVP plans or out-of-sync diagrams:

| Category | English Version | 中文版 | What It Is For |
| :--- | :--- | :--- | :--- |
| **Visual Diagrams** | [Overview SVG](docs/assets/01_system_overview_en.svg) · [Swimlane SVG](docs/assets/02_swimlane_workflow_en.svg) · [Draw.io Source](docs/assets/architecture_en.drawio) | [全景图 SVG](docs/assets/01_system_overview_zh.svg) · [泳道图 SVG](docs/assets/02_swimlane_workflow_zh.svg) · [Draw.io 源文件](docs/assets/architecture_zh.drawio) | Visual architecture & 4-swimlane workflow (previewable directly on GitHub) |
| **Architecture & Modules** | [`docs/en/01_architecture_modules.md`](docs/en/01_architecture_modules.md) | [`docs/zh/01_architecture_modules.md`](docs/zh/01_architecture_modules.md) | Detailed specs for M1–M8 modules, UI workflows, AI lab-report cross-check, and safety guardrails |
| **Database Schema** | [`docs/en/02_database_schema.md`](docs/en/02_database_schema.md) | [`docs/zh/02_database_schema.md`](docs/zh/02_database_schema.md) | ER diagram and field definitions for all 12 core tables (6 shared libraries + 6 workflow tables) |
| **MVP Plan & Roadmap** | [`docs/en/03_mvp_roadmap.md`](docs/en/03_mvp_roadmap.md) | [`docs/zh/03_mvp_roadmap.md`](docs/zh/03_mvp_roadmap.md) | **Single authoritative MVP scope**, acceptance criteria, 3-phase evolution roadmap, and 5 open tech decisions (ADRs) |
| **Data Collection Template** | [`docs/templates/coating_additive_data_template_v2.xlsx`](docs/templates/coating_additive_data_template_v2.xlsx) | [`docs/templates/coating_additive_data_template_v2.xlsx`](docs/templates/coating_additive_data_template_v2.xlsx) | Upgraded V2 bilingual (EN/ZH) 6-sheet factory data template (structured raw material specs, quantity basis, reusable base coating masterbatch) |
| **Industry Benchmark** | [`docs/en/04_citrine_benchmark.md`](docs/en/04_citrine_benchmark.md) | [`docs/zh/04_citrine_research_report.md`](docs/zh/04_citrine_research_report.md) | Technical teardown of Citrine Informatics (GEMD data model, Lolo uncertainty-quantified ML, and commercialization lessons) |

## 4. Current Project Stage

We are currently in **Phase 1 (MVP) Pre-Kickoff Alignment**:
1. Finalize factory data conventions using `coating_additive_data_template_v2.xlsx` and collect 5–10 real anonymized lab reports / TDS files.
2. Align engineering & research teams on the 5 open technical decisions (`ADR-01` to `ADR-05` in [`docs/en/03_mvp_roadmap.md`](docs/en/03_mvp_roadmap.md)).
3. Execute the 6-week single-category MVP closed loop (e.g., waterborne silicone defoamers).
