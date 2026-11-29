# 03. Product Roadmap & Authoritative MVP Development Plan (V1.0)

**English** | **[简体中文](../zh/03_mvp_roadmap.md)**

> **Purpose of This Document:** This is the **single authoritative MVP plan** for the project (consolidating all prior draft acceptance criteria). We use **Rolling Wave Planning**: Phase 1 (MVP) is defined in full detail, while Phase 2 & Phase 3 set clear milestones and entry gates to be refined after factory validation and competitive research alignment.

## 1. Three-Phase Evolution Roadmap

| Phase | Strategic Goal | Target Timeline | Exit Gate to Next Phase |
| :--- | :--- | :--- | :--- |
| **Phase 1: Single-Category MVP** | Validate closed-loop workflow & human-AI value | 4–6 weeks | Complete ≥1 real Benchmark Replication and ≥1 real Formulation Optimization multi-round loop on 1 additive category (e.g., waterborne defoamer); confirm low data-entry friction and useful AI insights |
| **Phase 2: Multi-Category & Knowledge Platform** | Expand from project tool to enterprise R&D hub | Months 2–4 | Expand to dispersants, wetting/leveling agents; add batch multi-document parsing & conflict comparison, external literature/patent RAG, click-to-highlight PDF bounding boxes, and multi-agent specialization |
| **Phase 3: Data Flywheel & Hybrid ML Moat** | Combine LLM reasoning with small-data quantitative ML | Month 5–6+ | Once **50–100+ comparable runs** accumulate per system, plug in chemical featurization + uncertainty-quantified small-data ML (Citrine Lolo / Bayesian optimization) as an Agent Tool |

## 2. Phase 1 (MVP) Scope: Must-Have vs. Won't-Have

### Must-Have (In Scope for Phase 1)
1. **Production-Ready 12-Table Database:** Build the full schema in `02_database_schema.md` upfront (structured material KV specs, reusable base coating masterbatch, `Spec`/`Run` separation, strict `tenant_id` isolation).
2. **M1–M2 Ingestion & AI Cross-Check:** Web structured forms + single-file VLM parsing for third-party lab analysis reports/spectra and optional TDS/MSDS, flagging anomalies in a **lightweight Side-by-Side Verification UI** (left PDF preview + right pre-filled form).
3. **M3–M4 Scoped Retrieval & Plan Generation:** Backend SQL (internal actual runs) + lightweight RAG (uploaded project docs only) feeding a fixed 3-step LLM pipeline outputting validated 9-field plan cards.
4. **M5–M6 Deterministic Validation & Lock:** Code-enforced checks on units, quantity basis, dosage bounds, process limits, and citation existence (max 2 auto-retries) + immutable version locking upon engineer approval.
5. **M7–M8 Execution & Feedback Loop:** 1-click copy from locked `Spec` to `Run`, 1-click base coating masterbatch selection, programmatic comparable diffing, and next-round AI recommendations.

### Won't-Have (Explicitly Deferred from Phase 1)
* **No external public paper/patent RAG** (Phase 2).
* **No pixel-level click-to-highlight PDF bounding boxes** (Phase 2).
* **No custom ML performance prediction model training** (Phase 3; never output fabricated precision numbers or success probabilities).
* **No generic merged-cell legacy Excel parser** (use web forms + clean V2 template).
* **No automated full-formula inversion from raw spectra** (focus on reading & cross-checking lab analysis reports + clear FTIR/NMR attachments).

## 3. Core MVP Acceptance Gates

Before factory pilot launch, the software must pass these core verification scenarios using **real anonymized attachments (≥10 files) and 2 real paths**:
1. **Dual-Entry Closure:** Both Benchmark Replication (with lab report/spectra) and Formulation Optimization (with baseline run) complete full `Input → Review → Lock → Run → Diff → Next Round` cycles.
2. **Anti-Hallucination & Retry Cap:** Out-of-bounds parameters, mixed quantity bases, non-existent materials, and fabricated citation IDs are blocked by M5; auto-revision halts after 2 retries and escalates to human review.
3. **Immutability & Data Integrity:** Unapproved/blocked plans cannot start runs; editing a locked spec creates a new version; true `0`, `not_tested`, and failed runs are stored distinctly.
4. **Strict Tenant Isolation:** Cross-tenant requests across APIs, files, RAG indices, AI contexts, and exports return zero unauthorized data.
5. **Honest Output Boundaries:** No unverified precision performance predictions or "exact formula replicated" claims.

## 4. Open Technical Decisions (To Finalize with Dev & Research Teams)

| ID | Decision Topic | Options to Evaluate | Key Trade-Off |
| :--- | :--- | :--- | :--- |
| **ADR-01** | **LLM & Multimodal VLM Selection** | Frontier APIs (Gemini / GPT-4o / Claude) vs. Domestic APIs (Qwen-VL / DeepSeek) vs. Self-hosted | Chemical reasoning quality & PDF/spectrum accuracy vs. factory data-residency requirements |
| **ADR-02** | **Orchestration Architecture** | Deterministic state machine (Workflow / LangGraph) vs. autonomous multi-agent framework | Chemical R&D prioritizes reproducibility; deterministic workflow recommended for MVP |
| **ADR-03** | **PDF Parsing Pipeline** | Pure VLM page-image reading vs. MinerU / Docling layout parser + LLM structuring | Extraction accuracy on complex lab report tables vs. engineering overhead |
| **ADR-04** | **Core Tech Stack** | Recommended baseline: Python (FastAPI) + PostgreSQL (`pgvector`) + React/Next.js + Docker | Smooth path to Phase 3 Python scientific ML ecosystem (RDKit / Lolo / scikit-learn) |
| **ADR-05** | **Competitive Differentiation Check** | Cross-check against research team's competitor teardown | Ensure MVP focuses tightly on two-tier coating additive modeling + AI lab-report cross-check |
