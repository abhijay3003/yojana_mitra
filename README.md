# Yojana Mitra

**Multilingual, Agentic, Neurosymbolic Indian Government Welfare-Scheme Copilot**

> **Disclaimer:** *Informational only. Verify on the official portal.*

Yojana Mitra helps citizens, CSC operators, and Anganwadi/ASHA field workers discover eligible Central and State welfare schemes across **English, Telugu (తెలుగు), Hindi (हिन्दी), Kannada (ಕನ್ನಡ), and Tamil (தமிழ்)**—combining hybrid CPU multilingual retrieval, a typed GraphRAG knowledge graph, a stateful multi-agent orchestrator, and a **100% deterministic JSON-logic rule engine**.

**Core Neurosymbolic Invariant:** *Eligibility verdicts come ONLY from the deterministic 10-field JSON-logic rule engine. Hosted LLMs explain, translate, and summarize—never decide eligibility.*

---

## System Architecture

```mermaid
flowchart LR
    U[Citizen / Field Worker / IVR / WhatsApp] --> PII[DPDP PII Masker\nAadhaar · Phone · PAN · Email · Name]
    PII --> R[Router Agent\n5-Lang + 5-Intent Classifier]
    R -->|Scam Intent| SC[Scam Checker\nOfficial .gov.in Domain + Phishing Heuristics]
    R -->|Multi-hop Query| GR[GraphRAG Retriever\nTyped 6-Node / 5-Edge KG]
    R -->|Scheme / Doc Query| HR[CPU Hybrid Retrieval Stack\nBM25 + Concept-Vector/Char-Ngram + Token Dice MaxSim -> RRF -> Heuristic Reranker]
    HR --> RE[Deterministic Rule Engine\n10-Field JSON-Logic + Disjunctive any_of Evaluator]
    GR --> RE
    RE --> CF[Counterfactual Solver\nMinimal-Change Eligibility Search]
    RE --> OPT[F1 Benefit Stack Optimizer\nMutual-Exclusion Max-Value Solver]
    RE --> REJ[F7 Rejection Risk Predictor\nDBT / Aadhaar-Bank / Doc Checks]
    RE --> V[CRAG / Self-RAG Verifier\nGrounded-Fact Gate + Max 2 Retries]
    V --> LLM[Hosted Gemini API Proxy\nExplains Verdict Only · Offline Deterministic Fallback]
    LLM --> OUT[Multilingual Response + Portal Link + Disclaimer]
```

> **Honest Retrieval Component Naming:** Under the 8 GB RAM CPU-only constraint, the default runtime does **not** load neural BGE-M3, ColBERT, or cross-encoder weights. `retrieval/bge_m3.py` implements `ConceptVectorCharNgramEncoder` (with an optional `use_dense_e5=True` flag for CPU `intfloat/multilingual-e5-small` when `sentence-transformers` is installed), `retrieval/colbert.py` implements `TokenDiceMaxSimRetriever`, and `retrieval/reranker.py` implements a calibrated `HeuristicReranker`. GPU fine-tuning notebooks (`N1`–`N6`) are prepared separately in `/notebooks/`.

---

## One-Command Setup & Offline Demo Mode

### Live Full-Stack Web App (Express + Vite + React, Port 3000)
Runs immediately in **offline deterministic summary mode** using `/data/cached_schemes.json` (113 Central, Telangana, Andhra Pradesh, Karnataka, and Tamil Nadu schemes). When `GEMINI_API_KEY` is configured in the server environment, live multilingual explanations are generated server-side while eligibility remains strictly deterministic.

```bash
npm install
npm run dev
# Open http://localhost:3000
```

### Python 3.11 Backend, Tests & Evaluation Harness
```bash
# Run all 86 unit & integration tests (PII masker, pipeline, rule engine, counterfactuals, agents, OCR, IVR)
python3 -m unittest discover -s tests -p "test_*.py" -v

# Rebuild cached_schemes.json + diff log + index stats
python3 -m pipeline.build_cached_schemes

# Run independent hand-labelled evaluation (40 verdicts + 67 zero-scheme-name paraphrased queries)
python3 -m eval.independent_eval

# Run full in-distribution evaluation suite (seed=42) & CI gate
python3 -m eval.ci_gate

# Optional: FastAPI + Streamlit (after pip install -r requirements.txt)
uvicorn app.api:app --host 0.0.0.0 --port 8000
streamlit run app/ui.py --server.port 8501

# Docker Compose (API + UI)
docker compose up --build
```

### Deploy (Google Cloud Run / Render)

The repo ships with a production `Dockerfile` (`node:20-slim`, `PORT=8080`, `NODE_ENV=production`) and respects `process.env.PORT`.

- **Cloud Run:**
  ```bash
  gcloud run deploy yojana-mitra \
    --source . \
    --region asia-southeast1 \
    --allow-unauthenticated \
    --set-env-vars GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
  ```
- **Render:** Create a new **Web Service** from this repository (Runtime: **Docker**), set environment variable `GEMINI_API_KEY` (optional—without it, the app runs in **offline deterministic summary** mode using the cached 113-scheme catalog), and deploy.

---

## Honest Evaluation Scorecard (Seed = 42)

We separate our **Independent Hand-Labelled Suite** (labels written by hand without calling the system under test, and queries containing zero scheme names) from our **Self-Labelled In-Distribution Suite** (which carries circularity caveats noted explicitly below). **No rows in `data/gold/verify.csv` have been human-reviewed yet:** `59` rows are queued in `in_audit_sample` (`17.4%` of 340 total rows / `20.3%` of 290 non-audio rows—not 20% of 340, which would be 68) and all `59` remain `review_status=PENDING`.

### 1. Independent Hand-Labelled Suite (`eval/independent_eval.py` -> `data/processed/independent_eval.json`)

- **Verdict Accuracy (40 hand-labelled cases from `eligibility_text`; 16 `ELIGIBLE`, 16 `NOT_ELIGIBLE`, 8 `NEEDS_INFO` with exact boundary & missing-field cases):**
  - **Before bug fix:** `39/40 (97.5%)` — independent audit caught a real rule-engine bug: `IN_STANDUP_INDIA` lacked disjunctive `any_of` support for `"SC/ST OR Female entrepreneur"`, misclassifying Female GEN entrepreneur (`V16`) as `NOT_ELIGIBLE`.
  - **After `any_of` fix:** **`40/40 (100.0%)`** (`0` disagreements).
- **Zero-Scheme-Name Paraphrased Retrieval (`67` queries across `en`, `hi`, `te`, `kn`, `ta`; split into Primary `37` tuning split + Held-out `30` blind split; verified 0 scheme-name leaks):**

| Split & Mode | Hit@5 (Before) | MRR (Before) | Hit@5 (After) | MRR (After) | Avg Latency (After) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Primary 37 — BM25** | 83.78% (31/37) | 0.6189 | 83.78% (31/37) | 0.6189 | 0.21 ms |
| **Primary 37 — Concept-Vector + Char-Ngram** | 89.19% (33/37) | 0.7239 | 94.59% (35/37) | 0.8649 | 3.59 ms |
| **Primary 37 — RRF (`bm25+concept_vec+dice_maxsim`)** | 89.19% (33/37) | 0.7563 | 94.59% (35/37) | 0.8536 | 31.29 ms |
| **Primary 37 — Full (`rrf + heuristic_reranker`)** | 89.19% (33/37) | **0.6288** | **94.59% (35/37)** | **0.8671** | 32.01 ms |
| **Held-out 30 (Blind) — BM25** | 93.33% (28/30) | 0.8833 | 93.33% (28/30) | 0.8833 | 0.24 ms |
| **Held-out 30 (Blind) — Concept-Vector + Char-Ngram** | 90.00% (27/30) | 0.7611 | 96.67% (29/30) | 0.8917 | 3.81 ms |
| **Held-out 30 (Blind) — RRF** | 96.67% (29/30) | 0.8972 | 96.67% (29/30) | 0.9056 | 32.52 ms |
| **Held-out 30 (Blind) — Full (`rrf + heuristic_reranker`)** | 96.67% (29/30) | **0.8789** | **96.67% (29/30)** | **0.9056** | 36.22 ms |
| **Combined 67 — Full (`rrf + heuristic_reranker`)** | 92.54% (62/67) | **0.7408** | **95.52% (64/67)** | **0.8843** | 33.90 ms |

*What changed:* Precomputed Dice bigram sets cut RRF/Full latency by ~5.7x (`~188 ms -> ~33 ms`). Removing noisy uncalibrated boosts in `HeuristicReranker` eliminated the `-0.1275` MRR degradation on Primary 37 (`0.6288 -> 0.8671`) and lifted blind Held-out 30 MRR (`0.8789 -> 0.9056`), matching or beating RRF on both splits. Remaining 3 misses on Combined 67 are Hindi colloquial paraphrases (`IP12` firewood stove, `IP15` street pushcart loan, `HO12` baby girl savings account) where lexical Hindi stopwords outvote cross-lingual concepts; installing optional `sentence-transformers` (`use_dense_e5=True` -> `intfloat/multilingual-e5-small`) or running Kaggle notebook `N1` targets these remaining gaps.

### 2. Self-Labelled In-Distribution Suite (`eval/run_all_evals.py` -> `data/processed/eval_report.json`)

> **Circularity & Scope Caveats (Read Before Interpreting 100% Numbers):**
> - `questions_100.jsonl` queries contain scheme names/keywords from the catalog, making lexical matching far easier than zero-scheme-name paraphrased queries.
> - `profiles_50.jsonl` labels were generated by calling `rules.engine.evaluate` itself (`43/50` are `NOT_ELIGIBLE`), so `100%` on `profiles_50` only tests regression determinism—use the **40-case hand-labelled verdict suite** above for real accuracy.
> - `faithfulness = 1.00` checks whether facts injected into the deterministic summary template appear in that same template (not an external LLM-as-judge audit).
> - `scam_f1 = 1.00` was measured on 100 author-written synthetic messages (`50` scam / `50` official), not live citizen WhatsApp forwards.

| Metric | Target | Exact Measured | Status | Notes / Cause & Fix |
| :--- | :--- | :--- | :--- | :--- |
| **PII Masker Unit Tests (P0)** | 30 / 30 pass | **30 / 30** (86/86 total suite) | **PASS** | Aadhaar, phone, PAN, email, EN/TE/HI names masked |
| **Retrieval Hit@5 (In-Distribution)** | >= 92% | **100.0%** (MRR `0.9850`) | **PASS** | 100 scheme-name queries; independent zero-name Hit@5 = `95.52%` |
| **GraphRAG Multi-Hop Accuracy** | >= 80% | **100.0%** | **PASS** | 40 self-labelled multi-hop queries; BM25 baseline `65.0%` (`+35.0` pts) |
| **Deterministic Verdict Accuracy** | >= 95% | **100.0%** | **PASS** | Self-labelled `profiles_50` (43/50 `NOT_ELIGIBLE`); independent 40-case = `100.0%` |
| **Counterfactual Correctness** | = 100% | **100.0%** | **PASS** | All 50 counterfactuals self-verified via `engine.evaluate()` |
| **Benefit Stack Optimizer Gain (F1)** | > Naive Top-1 | **+207.65%** avg annual gain | **PASS** | Enforces mutual exclusion (e.g., TS vs KA schemes) |
| **CRAG / Self-RAG Faithfulness** | >= 0.90 | **1.00** | **PASS** | Caveat: checks template-injected grounded facts on 20 deterministic runs |
| **Intent Classifier Macro F1** | >= 0.90 | **0.9173** | **PASS** | 125 synthetic multilingual queries; `N4` Kaggle notebook ready |
| **Scam Detector F1** | >= 0.92 | **1.00** | **PASS** | Caveat: 100 author-written synthetic messages (`50` scam / `50` `.gov.in`) |
| **Document OCR Field Accuracy** | >= 90% | **100.0%** | **PASS** | 5 clean text fixtures (not noisy camera photos); zero-Aadhaar redaction |
| **End-to-End Latency p95** | < 8.0 s | **0.0256 s** (`25.6 ms`) | **PASS** | CPU deterministic orchestration (excludes external LLM API call) |
| **Query Drift PSI** | < 0.20 | **0.0261** (`OK`) | **PASS** | Monitored via `/mlops/drift.py` |
| **Fine-Tuned Embedder Gain (N1)** | >= +10 pts | `PENDING (Kaggle T4)` | **MISSED** | No local GPU (8 GB CPU). Run `notebooks/N1_embedder_ft.ipynb` |
| **Rule Extractor Field F1 (N3)** | >= 0.85 | `PENDING (Kaggle T4)` | **MISSED** | No local GPU. Run `notebooks/N3_extractor_ft.ipynb` |
| **QLoRA + DPO Win Rate (N6)** | >= 65% | `PENDING (Kaggle T4)` | **MISSED** | No local GPU. Run `notebooks/N6_qlora_dpo.ipynb` |
| **Telugu ASR WER (50 Real Audio)** | <= 20% | `PENDING` (fixture WER `2.68%`) | **MISSED** | 0 real recordings collected; requires human recording sprint |
| **Cached Welfare Schemes Count** | >= 500 (Day-1 >= 100) | `113` cached | **MISSED** | Day-1 gate (>=100) PASSED; set `DATA_GOV_IN_API_KEY` to scale to 500+ |
| **Real User Queries Logged** | >= 200 | `0` (pre-launch) | **MISSED** | Begins post-deployment with Langfuse & MLflow active |
| **User Usability Test (SUS, n=10)** | n = 10 | `0 / 10` (pre-launch) | **MISSED** | Requires 10 human citizen/field-worker sessions |

---

## Privacy & DPDP Act 2023 Guarantees

- **Pre-Log & Pre-LLM Masking:** `/privacy/pii_masker.py` and `/src/lib/piiMasker.ts` redact Aadhaar (12-digit + spaced/hyphenated), Indian mobile numbers, PAN cards, emails, and multilingual applicant names before any log or hosted API call.
- **Zero Aadhaar Storage:** Aadhaar fields are stripped on ingest (`mask_dict` never persists any key containing `aadhaar`).
- **Ephemeral OCR:** `/ocr/doc_scan.py` deletes uploaded document buffers/files immediately inside a `finally:` block after structured field extraction.
- **Explicit Consent & Portal Disclaimer:** Consent gate aligned with India's DPDP Act 2023 and persistent `"Informational only. Verify on the official portal."` disclaimer on Web, WhatsApp, and IVR surfaces.
- **Responsible Scraping:** `robots.txt` check, 1 req/sec rate limit, raw response caching, and documented ToS review in `/docs/DATA_LICENSE.md`.

---

## Repository Structure

```text
├── privacy/           # DPDP PII masker (Python)
├── pipeline/          # Scraper, PIB RSS, data.gov.in, cleaner, translator, diff log, scheduler
├── data/              # cached_schemes.json (113 schemes), processed eval/diff logs, gold/ JSONL + verify.csv (59 PENDING)
├── rules/             # JSON-logic schema, deterministic engine (with any_of), counterfactuals, F1 optimizer, F7 rejection predictor
├── retrieval/         # BM25, ConceptVectorCharNgramEncoder (+ optional E5), TokenDiceMaxSimRetriever, RRF, HeuristicReranker
├── graph/             # 6-node / 5-edge typed GraphRAG builder & multi-hop retriever
├── agents/            # Multilingual router, scam checker, LangGraph-style stateful pipeline + CRAG verifier
├── models/            # Generator for Kaggle T4 notebooks & model cards
├── notebooks/         # N1_embedder_ft.ipynb .. N6_qlora_dpo.ipynb (Kaggle/Colab T4, seed=42)
├── speech/            # ASR/TTS adapters + Telugu/Hindi/English IVR voice-tree simulator
├── ocr/               # Ephemeral document OCR & form auto-fill (zero Aadhaar retention)
├── app/               # FastAPI server, Streamlit UI, WhatsApp/Fieldworker/Alerts modules
├── eval/              # Gold set generator, independent_eval.py, ablations, fairness audit, CI gate
├── mlops/             # MLflow setup, Langfuse trace wrapper, PSI drift monitor
├── src/ & server.ts   # Production React + Express + Vite full-stack web dashboard (port 3000 / PORT)
├── tests/             # 86 unit & integration tests
└── docs/              # architecture.md, report.md, demo_script.md, DATA_LICENSE.md, PROGRESS.md, model_cards/
```
