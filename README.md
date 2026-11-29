# ChemAI R&D Platform — Coating Additive AI R&D System

**English** | **[简体中文](README.zh-CN.md)**

> An AI-assisted R&D platform purpose-built for **coating additives** (defoamers, dispersants, wetting & leveling agents). It combines LLM-based chemical reasoning and anomaly cross-checking, deterministic engineering rule validation, and a structured two-tier materials database to turn benchmark replication and formulation optimization into a traceable, reusable enterprise loop.

## 1. System Overview

![Coating Additive AI System Overview](docs/assets/01_system_overview_en.drawio.png)

*Editable source files: [English Draw.io](docs/assets/architecture_en.drawio) · [中文 Draw.io](docs/assets/architecture_zh.drawio) (open in [app.diagrams.net](https://app.diagrams.net/)).*

## 2. How the Platform Works

Coating additive development follows a **two-tier mixture hierarchy**: synthesizing/blending the additive itself (`Additive Prep`), dosing it into a base coating (`Application Testing`), and measuring neat and film performance (`Test Results`).

The platform supports **two distinct entry paths (choose one per project)**:
* **Entry A — Benchmark Replication (No Existing Formula):** Start with performance targets, a **third-party lab analysis report & spectra (required)**, and raw material/equipment limits (competitor TDS/MSDS optional). The AI first runs a **cross-check** on the lab report to flag chemical or ratio anomalies before generating candidate starting formulations.
* **Entry B — Formulation Optimization (With Historical Baseline):** Start with performance targets, a baseline formula, actual process steps, historical test results, and allowed adjustment bounds to generate targeted next-round experiments.

## 3. Repository Navigation

| Category | Document (EN / 中文) | Description |
| :--- | :--- | :--- |
| **Interactive Demo** | [Live Web Prototype (GitHub Pages)](https://stone441.github.io/chemai-rd-platform/) · [Source HTML](docs/demo/index.html) | Bilingual (ZH/EN) interactive walkthrough of M1–M8 & 6 Private R&D Libraries |
| **Visual Diagrams** | [Overview](docs/assets/01_system_overview_en.drawio.png) · [Swimlane](docs/assets/02_swimlane_workflow_en.drawio.png) · [Draw.io](docs/assets/architecture_en.drawio) | System overview & 4-swimlane workflow diagrams (previewable on GitHub) |
| **Architecture & Modules** | [Modules Spec](docs/en/01_architecture_modules.md) · [中文](docs/zh/01_architecture_modules.md) | M1–M8 roles, UI workflows, AI lab-report cross-check, and safety guardrails |
| **Database Schema** | [ER & 12 Tables](docs/en/02_database_schema.md) · [中文](docs/zh/02_database_schema.md) | ER diagram and field specs for 6 shared asset libraries + 6 workflow tables |
| **MVP Plan & Roadmap** | [MVP Roadmap](docs/en/03_mvp_roadmap.md) · [中文](docs/zh/03_mvp_roadmap.md) | Phase 1 MVP scope, acceptance gates, 3-phase roadmap, and 5 open ADRs |
| **Factory Data Template** | [Data Collection Template V2 (.xlsx)](docs/templates/coating_additive_data_collection_v2.xlsx) | Architecture-aligned 6-sheet factory template (color-coded, structured specs, base coating masterbatch) |
| **Industry Benchmark** | [Citrine Summary](docs/en/04_citrine_benchmark.md) · [中文全版](docs/zh/04_citrine_research_report.md) | Technical teardown of Citrine Informatics (GEMD, Lolo UQ, and ML roadmap) |

## 4. Current Project Stage

We are currently in **Phase 1 (MVP) Pre-Kickoff Alignment**:
1. Finalize factory data conventions using the V2 template and collect 5–10 real anonymized lab reports / TDS files.
2. Align engineering & research teams on the 5 open technical decisions (`ADR-01` to `ADR-05` in [MVP Roadmap](docs/en/03_mvp_roadmap.md)).
3. Execute the 6-week single-category MVP closed loop (e.g., waterborne silicone defoamers).
