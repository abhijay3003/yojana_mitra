# Neurosymbolic Multilingual Retrieval for Welfare-Scheme Eligibility

**Technical Report — Yojana Mitra (Seed = 42)**

---

## 1. Abstract

Millions of eligible Indian citizens miss Central and State welfare entitlements due to fragmented portals, complex multi-clause eligibility circulars, language barriers across regional Indic scripts, and widespread WhatsApp subsidy scams. Pure Large Language Model (LLM) chatbots cannot safely answer welfare eligibility questions because probabilistic text generation hallucinates income ceilings, confuses mutually exclusive state schemes, and leaks personally identifiable information (PII).

**Yojana Mitra** introduces a **neurosymbolic, privacy-first, multilingual copilot** engineered to run inference within strict resource bounds (8 GB RAM CPU-only local footprint, hosted API inference for generation with offline deterministic fallback, and Kaggle T4 training notebooks for offline fine-tuning). Our system separates language understanding from legal entitlement verification: a deterministic CPU hybrid retrieval stack (**BM25 + Concept-Vector/Char-Ngram Encoder + Token-level Dice MaxSim -> Reciprocal Rank Fusion -> Calibrated Heuristic Reranker**, with an optional `use_dense_e5=True` flag for CPU `intfloat/multilingual-e5-small`) and a 6-node typed GraphRAG knowledge graph surface candidate schemes across **English, Telugu, Hindi, Kannada, and Tamil**, while **100% of eligibility verdicts, minimal-change counterfactuals, and mutual-exclusion benefit stacks** are computed by a deterministic 10-field JSON-logic rule engine (supporting conjunctive and disjunctive `any_of` rules).

We report results across two strictly separated suites:
1. **Independent Hand-Labelled Suite (`eval/independent_eval.py`):** Labels written by hand directly from scheme `eligibility_text` without calling `rules.engine.evaluate`, and `67` paraphrased situation-style queries containing **zero scheme names**. After fixing a real disjunctive-rule bug caught on `IN_STANDUP_INDIA` (`39/40 -> 40/40 = 100.0%`) and calibrating `HeuristicReranker` on Primary `37` (`MRR 0.6288 -> 0.8671`), blind Held-out `30` achieved **96.67% Hit@5 (29/30) and 0.9056 MRR** (`95.52% Hit@5 / 0.8843 MRR` combined across `67` queries).
2. **Self-Labelled In-Distribution Suite (`/data/gold/*.jsonl`):** Useful for regression testing, reported transparently with circularity caveats (scheme names present in queries, `profiles_50` labelled by the engine itself with 43/50 `NOT_ELIGIBLE`, template-injected faithfulness check, and author-written synthetic scam messages).

---

## 2. System Design & Neurosymbolic Guarantees

### 2.1 Deterministic 10-Field JSON-Logic Rule Engine
Every welfare scheme in `/data/cached_schemes.json` (113 Central, Telangana, Andhra Pradesh, Karnataka, and Tamil Nadu schemes) encodes its official circular clauses against `/rules/schema.json` over 10 canonical citizen fields:

`age`, `income`, `state`, `category`, `gender`, `occupation`, `land`, `disability`, `bpl`, `residence`.

`rules.engine.evaluate(profile, scheme)` supports atomic predicates (`<=`, `>=`, `==`, `!=`, `in`, `not_in`) and disjunctive `any_of` clauses (added after independent evaluation uncovered that `IN_STANDUP_INDIA` allows *SC/ST OR Female entrepreneurs*). The hosted LLM (`gemini-4-hydrogen` via server-side proxy) receives only the PII-masked query and the rule engine's locked verdict—when `GEMINI_API_KEY` is absent, the app displays an explicit **Offline deterministic summary** label.

### 2.2 Honest Retrieval Component Architecture (CPU 8 GB Constraint)
We do **not** load neural BGE-M3, ColBERT, or neural cross-encoder weights by default:
- `retrieval/bm25.py` (`BM25Retriever`): Unicode script-aware Indic tokenizer + Okapi BM25.
- `retrieval/bge_m3.py` (`ConceptVectorCharNgramEncoder`, backward-compatible alias `BGEM3HybridEncoder`): Character 3-gram cosine + cross-lingual Indic welfare concept vector, plus optional `use_dense_e5=True` CPU support for `intfloat/multilingual-e5-small` via `sentence-transformers`.
- `retrieval/colbert.py` (`TokenDiceMaxSimRetriever`, backward-compatible alias `ColBERTRetriever`): Deterministic token-level Dice bigram MaxSim with precomputed bigram sets (`~5.7x` faster CPU latency).
- `retrieval/reranker.py` (`HeuristicReranker`, backward-compatible alias `CrossEncoderReranker`): Ratio-to-max RRF normalization + exact full-title boost (`+0.25`) + explicit wrong-state penalty (`-0.15`), avoiding the double-counting boosts that previously degraded MRR by `-0.1275`.

### 2.3 DPDP Act 2023 Privacy Architecture
Before any text is written to logs, MLflow, Langfuse, or sent to a hosted LLM API, `/privacy/pii_masker.py` (and `/src/lib/piiMasker.ts`) scrubs Aadhaar numbers, Indian mobile numbers, PAN cards, emails, and multilingual applicant names. Uploaded document buffers in `/ocr/doc_scan.py` are deleted immediately inside a `finally:` block after structured extraction, and `mask_dict` strips any Aadhaar key so Aadhaar numbers are never persisted.

---

## 3. Evaluation Suites & Audit Status

### 3.1 Independent Hand-Labelled Suite (`eval/independent_eval.py`)
- **40 Hand-Labelled Eligibility Cases:** Written strictly by reading `eligibility_text` (never calling `rules.engine.evaluate`). Balanced distribution: `16 ELIGIBLE` (40%), `16 NOT_ELIGIBLE` (40%), `8 NEEDS_INFO` (20%), including exact boundary limits (e.g., `age == 57`, `income == 500000`, `income == 500001`, `land == 0.49`) and missing-field cases.
- **67 Zero-Scheme-Name Paraphrased Queries:** Verified by `verify_no_scheme_names()` to contain **zero** catalog scheme titles across `en`, `hi`, `te`, `kn`, and `ta`. Split into **Primary 37** (used to diagnose reranker and concept gaps) and **Held-out 30** (strictly blind split for unbiased evaluation).

### 3.2 Self-Labelled In-Distribution Gold Files (`/data/gold/*.jsonl`)
- `questions_100.jsonl`: 100 in-distribution queries (20 per language; contain scheme titles/keywords).
- `profiles_50.jsonl`: 50 synthetic profiles (`43/50 NOT_ELIGIBLE`) whose labels were produced by `rules.engine.evaluate` itself (regression check only, not independent accuracy).
- `multihop_40.jsonl`: 40 synthetic relational multi-hop queries.
- `scam_messages_100.jsonl`: 100 author-written synthetic messages (`50` phishing lures, `50` `.gov.in` templates).
- `telugu_utterances_50.jsonl`: 50 code-mixed text fixtures (`0` real human audio recordings).
- **`verify.csv` Audit Queue Correction:** `59` rows are flagged `in_audit_sample=true` (`17.4%` of 340 total items / `20.3%` of the 290 non-audio items—**not** 20% of 340, which would be `68`). **Zero rows have been reviewed by a human (`review_status=PENDING` on all 59 rows).**

---

## 4. Quantitative Results

### 4.1 Independent Hand-Labelled Suite (Primary 37, Held-out 30 Blind, Combined 67)

**Verdict Accuracy (40 hand-labelled cases):**
- **Before:** `39/40 (97.5%)` — `V16 (IN_STANDUP_INDIA)` exposed a real engine limitation (no disjunctive `any_of` support for `"SC/ST OR Female entrepreneur"`).
- **After (`any_of` engine support):** **`40/40 (100.0%)`** (`0` disagreements).

**Zero-Scheme-Name Paraphrased Retrieval (Before vs After Reranker & Concept Fix):**

| Split & Mode | Hit@5 (Before) | MRR (Before) | Hit@5 (After) | MRR (After) | Avg Latency (After) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Primary 37 — BM25** | 83.78% (31/37) | 0.6189 | 83.78% (31/37) | 0.6189 | 0.21 ms |
| **Primary 37 — Concept-Vector + Char-Ngram** | 89.19% (33/37) | 0.7239 | 94.59% (35/37) | 0.8649 | 3.59 ms |
| **Primary 37 — RRF** | 89.19% (33/37) | 0.7563 | 94.59% (35/37) | 0.8536 | 31.29 ms |
| **Primary 37 — Full (`rrf + heuristic_reranker`)** | 89.19% (33/37) | **0.6288** | **94.59% (35/37)** | **0.8671** | 32.01 ms |
| **Held-out 30 (Blind) — BM25** | 93.33% (28/30) | 0.8833 | 93.33% (28/30) | 0.8833 | 0.24 ms |
| **Held-out 30 (Blind) — Concept-Vector + Char-Ngram** | 90.00% (27/30) | 0.7611 | 96.67% (29/30) | 0.8917 | 3.81 ms |
| **Held-out 30 (Blind) — RRF** | 96.67% (29/30) | 0.8972 | 96.67% (29/30) | 0.9056 | 32.52 ms |
| **Held-out 30 (Blind) — Full (`rrf + heuristic_reranker`)** | 96.67% (29/30) | **0.8789** | **96.67% (29/30)** | **0.9056** | 36.22 ms |
| **Combined 67 — Full** | 92.54% (62/67) | **0.7408** | **95.52% (64/67)** | **0.8843** | 33.90 ms |

Per-language Combined 67 Hit@5 (`full`): `en 18/18 (100%)`, `te 14/14 (100%)`, `kn 11/11 (100%)`, `ta 10/10 (100%)`, `hi 11/14 (78.6%)`. All 3 remaining misses (`IP12`, `IP15`, `HO12`) are colloquial Hindi queries without scheme names where BM25/MaxSim Hindi stopword overlap outvoted the cross-lingual concept encoder. Optional CPU `intfloat/multilingual-e5-small` (`use_dense_e5=True`) is wired into `ConceptVectorCharNgramEncoder` and activates automatically when `sentence-transformers` is installed (currently not installed in the base container).

### 4.2 Self-Labelled In-Distribution Suite (Regression Metrics with Caveats)

| Component | Metric | Measured | Caveat |
| :--- | :--- | :---: | :--- |
| Retrieval (`questions_100`, `full`) | Hit@5 / MRR | 100.0% / 0.9850 | Queries contain scheme names (in-distribution) |
| GraphRAG (`multihop_40`) | Multi-Hop Acc | 100.0% vs 65.0% BM25 | Self-labelled relational queries |
| Rule Engine (`profiles_50`) | Verdict Acc | 100.0% | Self-labelled by engine (`43/50 NOT_ELIGIBLE`); see independent 40-case suite |
| Counterfactual Solver (`profiles_50`) | Self-Verified Acc | 100.0% | Verified via `rules.engine.evaluate` |
| Benefit Stack Optimizer (F1) | Avg Annual ₹ Gain | +207.65% vs Top-1 | Respects cross-state mutual exclusions |
| Multilingual Intent Router (`125` Qs) | Macro F1 | 0.9173 | Synthetic multilingual templates |
| Scam Detector (`100` msgs) | F1 Score | 1.0000 | Author-written synthetic messages, not live WhatsApp forwards |
| Ephemeral Document OCR (`5` docs) | Field Accuracy | 100.0% | Clean text fixtures, not noisy phone photos |
| CRAG / Self-RAG Verifier (`20` E2E) | Faithfulness | 1.0000 | Checks template-injected facts, not free-form LLM judge |
| End-to-End Orchestration (`20` E2E) | p50 / p95 Latency | 22.9 ms / 25.6 ms | Deterministic CPU path (excludes external LLM API RTT) |
| Input Query Drift Monitor | PSI | 0.0261 (`OK`) | Synthetic baseline vs shifted distribution |

---

## 5. Honest Gaps (`MISSED / PENDING` Milestones)

1. **GPU-Bound Training Notebooks (`N1`–`N6`):** Under the 8 GB RAM CPU-only dev constraint, no fine-tuning has been run locally (`N1` Embedder Gain, `N3` Rule Extractor F1, `N6` QLoRA + DPO Win Rate remain `MISSED / PENDING Kaggle T4`). All 6 notebooks and model cards are ready for free Kaggle/Colab T4 execution.
2. **Real Telugu Citizen Audio (`WER <= 20%`):** `0` real recordings collected (`fixture WER = 2.68%` on synthetic text only). Marked `MISSED`.
3. **Catalog Scale (`113` cached vs `500+` target):** Passes Day-1 gate (`>= 100`), marked `MISSED` against the `500+` production target until live OGD sync runs with `DATA_GOV_IN_API_KEY`.
4. **Human Audit & Usability (`0 / 59` reviewed, `0 / 200` real queries, `0 / 10` SUS):** All post-launch human validation gates remain honestly marked `MISSED / PENDING`.
