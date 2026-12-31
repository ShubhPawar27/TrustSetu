# MODEL.md — Model and Baseline Specifications

**Project:** TrustSetu360 × JANVISHWAS · **Version:** 1.3 · **Status:** Phase 15.2 ProofExtract, Phase 15.3 ExplainMyAlert, Phase 15.4 AskJANVISHWAS (`D-19`/`D-20` gated), and Phase 15.5 AnomalyLab offline synthetic research (`exp_15_5_001`, `D-17`/`D-21` gated; Prod NO-GO) verified on synthetic fixtures

## 1. Decision summary

The deployed product does **not** need an ML model for core grant totals, accounting validation, source-status handling, access control or publication. Existing deterministic `GrantTrace` rules are authoritative P0 behavior. The following are the only AI/model candidates supported by `PRD.md`:

| Capability | Approved priority | Recommended starting method | Deployment decision |
|---|---|---|---|
| ProofExtract | P1 | Native PDF text extraction; OCR for scans; rule/typed field parser | Conditional after MVP |
| ExplainMyAlert | P1 | Deterministic template backed by stored finding | No LLM needed |
| AskJANVISHWAS | P1 | Exact public-snapshot retrieval + templates; optional pretrained LLM if measured gain | Do not enable until citation/privacy gates pass |
| AnomalyLab | P2 | Rules + robust MAD baseline, then optional Isolation Forest | Offline research only |

`FEATURE.md` was not available with that capitalization; a supporting `feature.md` exists in the prior project kit. It proposes additional assistance ideas, but the PRD is authoritative and those extra features are not assumed approved. Model/library versions below must be pinned to the project's actually approved environment.

## 2. Model selection rationale and rejected alternatives

### 2.1 ProofExtract: OCR, not a custom financial predictor

- **Business problem:** Reduce manual transcription from NGO-uploaded invoices and vouchers without changing private ledger records automatically.
- **Input:** Authorized immutable PDF/JPG/JPEG/PNG document version; page/file metadata.
- **Output:** Candidate `invoice_reference`, `invoice_date`, `amount`, optional `description`, page number, extracted span, confidence if available, extraction engine/version, validation warnings.
- **Baseline:** Parse native text PDFs using a suitable vetted PDF parser; apply deterministic patterns and field-validation rules.
- **Conditional model:** Established pretrained OCR engine (e.g., Tesseract via a maintained integration) for scans. Evaluate prebuilt models before custom training.
- **Compute:** Prefer bounded CPU-only processing; impose document size/page/pixel/time caps. No GPU assumed.
- **Advantages:** No labelled training set necessary for initial use; preserves human-in-the-loop process; local processing can avoid sending private evidence to third parties.
- **Limitations:** Handwriting, stamps, rotated scans, multilingual documents, noisy images, multi-invoice pages and low-quality tables can fail. OCR confidence is not calibrated probability of field correctness. OCR cannot authenticate evidence.
- **Why not transformers/CNN training:** No approved labelled invoice dataset or demonstrated need; training from scratch would add cost and risk.

### 2.2 ExplainMyAlert: deterministic template

- **Input:** `finding` with `rule_code`, `rule_version`, `calculation_details`, typed operands, accessible `finding_records`, source version references.
- **Output:** Clear explanation with identical numeric values and source pointers; statement of uncertainty.
- **Method:** Versioned templates for defined rule IDs and conditions, using decimal strings. No statistical prediction or training.
- **Validation:** For every synthetic golden case, rule, values and record links must exactly match stored facts. Unsupported intent/fraud assertions are prohibited.
- **Why not LLM:** A deterministic rule already supplies the explanation. Free-text generation adds hallucination, privacy and latency risks without a necessary product advantage.
- **Optional future LLM:** Only to rewrite a prevalidated explanation. Must pass numeric/citation equivalence checks; fall back to template otherwise.

### 2.3 AskJANVISHWAS: structured retrieval first

- **Input:** Public question, public organization ID, selected reporting period and current published snapshot.
- **Output:** Answer text, approved fact identifiers/labels and source references, reporting period, publication timestamp, `answered` or `insufficient_evidence` status.
- **Baseline:** Fixed question intents → deterministic retrieval from published `public_snapshot_items` → templates. Supports exact financial/availability/project questions.
- **Optional model:** Hosted or local pretrained instruction-following model for varied language only after baseline comparisons and privacy/provider approval. No fine-tuning at first.
- **Retrieval:** Structured exact SQL from public read model. Approved public text lexical search can be considered if needed. No vector DB or embeddings until measured failure of simpler retrieval.
- **Advantages:** Source-limited answers, low latency and cost, easy numerical verification.
- **Limitations:** Baseline question coverage is narrower than open-ended conversation; LLM addition may hallucinate or misinterpret missing data.
- **Why not agent/tool calling:** The task is answering questions, not performing external actions. Giving a model privileged tools is unnecessary and unsafe.

### 2.4 AnomalyLab: robust statistics, optionally Isolation Forest

- **Business question:** Can non-fraud unusual-expense candidates be prioritized more efficiently than deterministic review rules?
- **Input:** Eligible authorized/de-identified historic expenses with amount, date, category, grant/project context and applicable budget/reference information.
- **Output:** Experimental normalized unusualness rank, feature contributions or descriptive signals where explainable; no criminality or NGO-level scores.
- **First baseline:** Existing deterministic rules plus category-conditioned median and median absolute deviation (MAD) with documented zero-MAD handling and minimum group size.
- **Conditional model:** Scikit-learn Isolation Forest on bounded tabular feature vectors if data volume, comparability and sample rights are adequate.
- **Compute:** CPU training/inference; no GPUs, distributed training, model-serving cluster or auto-retraining needed.
- **Advantages:** Unsupervised method does not require a large set of confirmed misconduct labels; useful as a research benchmark for review prioritization.
- **Limitations:** Outliers are not fraud; sparse/heterogeneous organizations produce misleading scores; contamination choice affects workload; data drift and feature leakage may dominate apparent quality.
- **Why not Logistic Regression / Random Forest / XGBoost / SVM:** Supervised training needs trustworthy, representative labels that have not been established. No classification target is approved.
- **Why not LSTM / Autoencoder / CNN / Transformer:** No evidence that sequential/image/deep architectures improve the defined small-data tabular problem enough to justify complexity.
- **Why not K-Means:** Cluster structure does not directly produce a defensible financial exception decision; simpler robust group baselines are more interpretable.

## 3. Dataset gates

| Capability | Required dataset | Gate before advancement |
|---|---|---|
| ProofExtract | Licensed/consented representative invoices and labelled fields; clean synthetic test documents may bootstrap technical tests | Documented permission, page/field gold labels, failure cases; separate clear PDFs and scans |
| ExplainMyAlert | Existing synthetic rule/finding fixtures | Exact calculation and citation checks all pass |
| AskJANVISHWAS | Versioned approved public snapshots and an independently authored Q&A gold set | Public-only input boundary, source mapping, period/absence coverage, injection tests |
| AnomalyLab | Lawfully obtained de-identified multi-period transaction history and reviewer-verified evaluation examples, if possible | Owner approves dataset comparability, size, leakage controls, annotation reliability and evaluation plan |

The availability of a suitable real NGO financial dataset, labelled invoice dataset, GPU budget or external model account is **not established**. Do not claim otherwise.

## 4. Output contracts and provenance

### 4.1 Extraction suggestion contract

Fields (conceptual, not application code):

- `document_version_id`: UUID of the permitted immutable source.
- `extractor_version`: reproducible parser/OCR version.
- `fields`: typed candidates; each has `field_name`, `suggested_value`, `page_number`, `source_span_or_region` when obtainable, `confidence` if the engine provides it, and `warnings`.
- `status`: `suggested`, `needs_manual_review`, or `unsupported_document`.
- `committed`: always false; no automatic finance mutation.

Amounts are output as decimal strings; dates as `YYYY-MM-DD`; absent values as null or omitted with explicit warnings, never fabricated zero.

### 4.2 ExplainMyAlert output

- `finding_id`, `rule_code`, `rule_version`, `explanation`, `observed_amount`, `expected_amount`, `difference_amount`, `source_references`, `limitations`.
- All numbers and links must exactly match already-authorized records.

### 4.3 Question-answer output

- `status`: `answered`, `insufficient_evidence`, or `unsupported_question`.
- `answer`: plain text, factual, neutral.
- `sources`: approved public fact references and source labels; **no private storage keys**.
- `reporting_period`, `published_at`, `snapshot_version`, `limitations`.

### 4.4 Anomaly research output

- `experiment_id`, `dataset_hash`, `feature_schema_version`, `model_name`, `model_version`, `ranking`, `score_definition`, `threshold_policy`, `evaluation_report`, `limitations`.
- Never serialize scores as 'fraud probability'.

## 5. Training and experiment strategy

### P0 and P1

No training required for deterministic checks, templates or initial PDF extraction. Pretrained OCR may be used without training. Optional LLM use is inference-only initially; no fine-tuning approved.

### Conditional P2 offline experiments

1. Freeze dataset rights, schema, manifest and hash.
2. Split temporally and group by NGO/project/grant to prevent near-identical records crossing partitions; keep exact duplicates together.
3. Fit categorical vocabularies, imputers/scalers and group statistics **only on training data**; never fit using validation/test data.
4. Record fixed random seed, feature and preprocessing versions, Python/library versions, train/evaluation windows, approval and resource budget.
5. Evaluate deterministic rules and MAD before optional Isolation Forest.
6. Select only a small, documented hyperparameter grid (e.g. tree count, sample size, alert-budget/contamination threshold); use validation, not test, to choose thresholds.
7. Treat independent holdout test data as read-once for final evaluation. Record sensitivity and subgroup failures.
8. Serialize only approved model/preprocessing artifacts to private versioned storage with checksum. Do not load arbitrary untrusted pickles.
9. No automatic promotion to live reviewer queue.

Early stopping and neural-network checkpoints are not relevant unless a future approved model actually needs them.

## 6. Evaluation framework

**All numbers below are proposals/requirements to verify, not observed results.** No benchmark has been run.

### 6.1 ProofExtract

- Field-level exact-match and normalized-match accuracy, separately by field and document type.
- Character error rate (CER) / word error rate (WER) where text labels exist.
- Manual correction count, average correction time, unsupported-document and time-out rates.
- Reject rate/abstention and incorrect high-confidence suggestion rate.
- Acceptance gate: **100%** of tested suggestions require explicit human confirmation before a ledger write; all candidate fields carry a source version and page; valid/invalid amount and date format checks pass. A numeric accuracy threshold must be approved after a representative gold set exists.

### 6.2 ExplainMyAlert

- Exact rule ID/version, amounts, calculation and source-reference match on every curated deterministic golden fixture.
- Zero unsupported claims of guilt in the curated adversarial language tests.
- Human reviewer comprehension time where a pilot study is possible; compare against rule-details-only baseline.

### 6.3 AskJANVISHWAS

- Answer accuracy and exact monetary/period match on a versioned gold question set.
- Citation correctness: each source resolves to an **approved current** snapshot fact and supports the claim.
- Abstention on missing, not-assessed, conflicting and unpublished data.
- Authorization: every negative cross-tenant/retraction test must block exposure.
- Prompt-injection attack success rate in an adversarial suite (goal: **zero successful unauthorized disclosures** in the tested cases, not an absolute security guarantee).
- Optional LLM must demonstrably improve coverage or clarity over templates without degrading correctness, privacy or operational budget; owner chooses final benchmark threshold.

### 6.4 AnomalyLab

- If **review-labelled** ground truth exists: Precision@K, Recall@K, reviewer false-positive count per 100 records, PR-AUC where relevant; F1/ROC-AUC only when valid class labels and evaluation design justify them.
- If labels do **not** exist: alert volume, rank stability, distribution shift and qualitative blinded reviewer assessment; **do not publish accuracy/precision/recall**.
- Compare identical budget K and periods for rules, MAD and Isolation Forest. Report confidence intervals or variation across approved splits when sample size permits.
- Promotion gate: demonstrated operational benefit over baselines on representative, independently reviewed data, with acceptable review burden and no unacceptable subgroup behavior. Without this gate, research stays offline.

## 7. Latency, cost and resource budget

- Target bounded CPU extraction for small supported documents; measure p50/p95 latency, worst-case page count and memory before establishing a service-level target.
- Deterministic explanations should be generated within ordinary existing API performance budget where practical.
- Public Q&A must be rate-limited, payload-limited and priced/budgeted if hosted inference is approved. Reject or abstain when budget exhausted; do not silently switch to unauthorized providers.
- P2 training should run offline within a documented developer-machine or approved compute budget. Avoid GPU and network-bound training unless evidence requires it.

## 8. Model artifact manifest

Each deployed/experimental artifact must record `model_or_engine_id`, version, immutable checksum, source code revision, dependencies, feature/input schema, training dataset manifest/hash where applicable, license, evaluation report, constraints, security approval, and rollback target. A deterministic rules/template version is also tracked, but must not be called an ML model.

## 9. Unresolved decisions

OCR provider/license and language support; document annotation ownership; real dataset availability and consent; optional LLM provider and data-retention terms; acceptable response time/cost; gold test-set and quality threshold; P2 subgroup/label adequacy; public-vs-private Q&A scope; model artifact format and sign-off. No model selection beyond the baselines is final until these decisions are approved.

---

## 10. Phase 15.1 Status (2026-11-27)

- **No models trained or deployed.**
- **Metric Suites Implemented & Tested (`ml/src/ml/evaluation/`):** `proofextract_metrics.py`, `explanation_metrics.py`, `retrieval_metrics.py`, `anomaly_metrics.py`, and `mlops_metrics.py` (`79/79` unit/pipeline tests passing).
- **Synthetic Evaluation Suites Ready:** `ml/datasets/golden/golden_fixture.json`, `ml/datasets/evaluation/explain_my_alert_cases.json` (`27` cases), `askjanvishwas_qa.json` (`200` cases), `proofextract_cases.json` (`4` cases + `100` annotated PDFs), and `anomaly_lab/` (`3,646` org-grouped records).

---

## 11. Phase 15.4 Evaluation & Embedding Models — AskJANVISHWAS (2026-11-29)

- **CPU ONNX Retrieval Models Verified (`ml/artifacts/askjanvishwas/model_manifest.json`):** `BAAI/bge-small-en-v1.5` (384d, MIT, unit-normalized, English MRR `1.0000`, query p50 `15.28 ms`) and `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384d, Apache-2.0, L2 normalized in `ONNXEmbeddingEngine`, English MRR `1.0000`, Multilingual HI/MR MRR `0.5000`, query p50 `16.22 ms`).
- **Benchmark Results (`ml/datasets/evaluation/askjanvishwas_v2.json`, `360` cases):** Hybrid RRF + deterministic grounded engine achieved Status accuracy `1.0`, Intent accuracy `1.0`, Recall@5 `1.0`, MRR `0.9763`, Answerability F1 `1.0`, Retraction accuracy `1.0` (`p50=19.61 ms`, `p95=37.75 ms`).
- **Live LLM Status:** `Experiment E` (`live LLM RAG`) remains `BLOCKED / NOT_RUN` (`D-19`/`D-20` pending; `DisabledProvider` default). `Experiment F` verified `5/5` grounding/anti-hallucination/race-guard checks. `AnomalyLab` (`§6.4`) remains unstarted (Phase 15.5).
