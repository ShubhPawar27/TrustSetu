# DATA_PIPELINE.md — AI Data Quality, Preprocessing and Provenance

**Project:** TrustSetu360 × JANVISHWAS · **Version:** 1.2 · **Status:** Synthetic Phase 15.1–15.2 ProofExtract V2 (`500` docs) & Phase 15.3 ExplainMyAlert V2 (`140` synthetic cases, `dataset_sha256: e8f9425f...`) generated and SHA-256 verified; real NGO pilot dataset remains blocked pending `D-17`–`D-21`

## 1. Purpose and boundaries

Define data preparation for PRD P1 ProofExtract/ExplainMyAlert/AskJANVISHWAS and optional P2 AnomalyLab while preserving the canonical records, tenant authorization and evidence-version history in `DATABASE.md`. This is **not** permission to acquire sensitive information or scrape government sites. The PRD's synthetic demo dataset supports workflow tests, not evidence of real-world predictive performance.

## 2. Source inventory and legal/operational status

| Source | Purpose | Status | Restrictions |
|---|---|---|---|
| `document_versions` and authorized private document bytes | ProofExtract input | Existing PRD-defined product source; implementation not verified | Tenant/role scope and consent; never public by default |
| `findings`, `finding_records`, `rule_runs`, relevant source data | ExplainMyAlert | PRD-defined | Exact authorized references; no free-form invented amounts |
| Current `public_snapshots` + `public_snapshot_items` | Public question answering | PRD-defined approved read model | Only currently published facts; no private join to raw ledgers |
| `source_records` | Provenance/observation dates | PRD-defined | Status is descriptive, not government certification |
| Synthetic NGO/expenditure/invoice fixtures | CI and technical baselines | Project demonstration concept only; inspect actual files before relying on them | Label synthetic; avoid claims of real-world validity |
| Consented/licensed annotated invoices | OCR evaluation and possible fine-tuning | **Not confirmed available** | Rights, privacy, redaction, annotations and retention must be approved |
| De-identified historical transactions plus reviewer evaluation labels | P2 anomaly research | **Not confirmed available** | Must pass rights, representativeness, group/time split and bias review |
| Government portal information | Manual source observation only | No approved live API | Never scrape restricted portals; source-date and terms required |

## 3. Dataset manifest and versioning

Each approved dataset release should have a private or safe-to-share manifest recording:

- Dataset ID and immutable version/hash; owner and approval.
- Source organization/category and legitimate purpose without unnecessary personal identities.
- License/permission, consent/de-identification method, permitted use and deletion/retention conditions.
- Collection/observation dates and reporting periods; document/source version references.
- Schema, record counts, deduplication strategy, excluded rows, null rates, data-quality summary.
- Gold-label definitions, annotation instructions, adjudication status where applicable.
- Split method, random seed, group/time boundaries and train/validation/test IDs or reproducible partition identifiers.
- Preprocessing/feature schema version and artifact checksum.

Never commit raw private NGO invoices, private prompts or unredacted financial spreadsheets into the public repository.

## 4. Shared ingestion controls

1. Authorize caller and requested organization/source version **before** loading bytes or text.
2. Verify file type from content, allowed MIME, byte/page/pixel limits, checksum and malware-screening procedure.
3. Persist or retain only permitted immutable source references; uploaded evidence must remain in private object storage.
4. Parse data with limits on memory, time, maximum document pages and nested content complexity.
5. Record processing version, warnings and provenance.
6. Normalize typed dates (`YYYY-MM-DD`), currencies (`INR` MVP) and amounts (exact decimal strings).
7. Separate structural missingness from a documented numeric zero.
8. Reject invalid structured outputs and explain the reason.
9. Keep originals and provenance; processing must never silently overwrite reviewed records.

## 5. ProofExtract preparation

### 5.1 Inputs

Supported MVP-upload formats are PDF, JPG, JPEG and PNG. P1 extraction reads an already-authorized immutable `document_version_id`; uploaded PDFs may be text-based or scanned images.

### 5.2 Parsing and preprocessing

- Prefer native PDF text extraction, maintaining page and text-span position when available.
- If native text is insufficient, selectively rasterize and OCR affected pages with bounded resolution.
- Apply cautious orientation corrections and whitespace normalization; retain original bytes and page indices.
- Extract candidate invoice ID, date, amount and optionally description/vendor from text; use layout clues but no unapproved free-text guessing.
- Validate date ambiguity, decimal separators, negative/credit amounts, multiple totals and currency consistency. Present ambiguity for human review.
- Store input source, page, extraction method/version and warnings alongside the candidate result; avoid inventing calibrated field confidence.

### 5.3 Missing and duplicate handling

- Missing extracted value → `null`/unavailable with a clear warning; never populate zero by default.
- Same uploaded document hash may indicate duplicate bytes, **not** a verified duplicate payment or document authenticity.
- Duplicate invoice numbers are investigated using existing rules; not automatically suppressed.
- Failed OCR → manual entry remains available. No automatic financial write.

### 5.4 Annotation/gold data

For a representative evaluation set, annotate each applicable field using a documented field dictionary, source page and correct typed value. Use double-review or adjudication for ambiguous documents if sample size permits. Store annotation files privately under an approved retention policy; avoid donor/beneficiary personal data where not needed.

## 6. ExplainMyAlert data contract

Read only authorized, existing `finding` and linked input records. Preserve rule code/version, immutable input fingerprint, exact `NUMERIC` operands, dates, source identifiers and status limitations. Use deterministic templates as the evaluation baseline; do not create a learned training dataset for arithmetic explanations. A historical finding's original inputs must remain stable even if the current ledger has been corrected.

## 7. AskJANVISHWAS retrieval data

### Public Q&A source filter

- Current snapshot must be `published` at retrieval and again before response.
- Use only its `public_snapshot_items`, public-safe source labels/URLs, reporting period and publication time.
- No join to unpublished `organizations` private fields, unapproved `source_records` or private `document_versions` for the public question path.
- Enforce item types and expected units; a source observed externally is not automatically certified.
- Never convert unavailable, not assessed or not applicable into numerical zero.
- Retraction or supersession invalidates old material for **current public answers**.

### Future approved public text retrieval

Only when structured facts are insufficient for genuine approved use cases: parse approved public text with source version and section/page metadata; segment by natural sections then bounded token chunks with overlap only as necessary. Retrieve with exact organization/publication filters **before** any lexical/semantic ranking. Avoid embedding private data. Validate every cited chunk against the same current publication version.

### Gold question dataset

Include supported/unanswerable queries, contradictory periods, ambiguous NGO names, missing data, number formatting, publication supersession, retraction, prompt injection, reputational accusations and false external-source claims. Label expected facts and approved source references. Keep evaluator and implementation author roles separated where possible.

## 8. AnomalyLab P2 dataset gate

### 8.1 Eligibility

Do not begin model fitting until data rights, de-identification quality, time coverage, group comparability and a defensible review-label method are approved. A few synthetic transaction rows are insufficient to establish model value.

### 8.2 Candidate fields

- Expense amount and date.
- Grant/project/category identifiers encoded for the permitted research purpose.
- Relevant period, budget allocation, invoice-reference existence and current posted/superseded state.
- Source completeness/missingness features if permitted and recorded at the prediction cutoff.

Exclude unnecessary identity/contact data, beneficiary information and government/source status as a reputational proxy.

### 8.3 Cleaning and transformations

- Use only eligible current financial records for current-snapshot experiments; preserve previous versions for audit.
- Validate amount precision, allowed currency and date.
- Identify exact duplicates and same-invoice candidates separately; keep recurring legitimate spending available for false-positive measurement.
- Use `log1p` for nonnegative amounts only if justified; analyze zero/negative adjustments separately.
- Compute category-conditional medians/MAD and ratio-to-allocation only when denominator and comparable sample sizes are valid.
- Encode categorical features from training only, including explicit unknown-category handling.
- Fit imputers/scalers on training split only; missingness itself may be informative but must not be confused with misconduct.
- Document how sparse categories and unseen organizations are handled; allow abstention/unsupported group when data is insufficient.

### 8.4 Splits and leakage prevention

- Split chronologically where prospective behavior matters; hold out later periods for evaluation.
- Group transactions by organization/project/grant where overlapping related history would leak.
- Prevent duplicate/superseded records and imported aliases from appearing across partitions.
- Do not include reviewer outcome, future corrections, post-execution evidence or labels created after inference cutoff as features.
- Select thresholds and hyperparameters using training/validation only. Reserve a distinct holdout test for the final assessment.
- For rare-event evaluation, do not resample or rebalance the holdout distribution; report original prevalence and alert volume.
- Use class-weighting or imbalance correction only if a future **approved supervised** task and reliable labels exist.

## 9. Quality checks and stop conditions

| Check | Required action when failing |
|---|---|
| Unauthorized source | Reject before loading |
| Missing document version/source | Abort or abstain; preserve evidence status |
| Unsupported file or size | Return explicit error; allow manual entry |
| Invalid dates/amounts | Mark candidate invalid; do not auto-write |
| Source publication not current | Do not serve as current public answer |
| Missing evaluation gold labels | Report descriptive diagnostics only; no predictive accuracy claim |
| Leakage across splits | Reject experiment until corrected |
| Category group too small | Abstain from category-normalized score |
| Training/inference feature schema differs | Reject inference/version mismatch |
| Dataset retention/consent undefined | Block real-data experiment |

## 10. Preprocessing consistency

The same versioned normalization and typed feature contract must be applied at training/evaluation and inference. Bundle preprocessing configuration with any model artifact and unit-test every feature's data type, missingness, category behavior and output dimensionality. Never refit preprocessing on production requests.

## 11. Privacy and access lifecycle

Authorize source read before preprocessing; keep temporary files private and short-lived; minimize logging; do not cache private text across tenants; propagate retraction, membership revocation and deletion restrictions to any derived index/cache. For hosted inference, obtain explicit provider and data-retention approval first. Synthetic data must remain labelled synthetic in all reports.

## 12. Dataset readiness and deliverables

- **P1 technical fixture:** a small versioned synthetic/authorized PDF-image set with gold field annotations and ambiguous examples.
- **P1 public Q&A fixture:** current approved snapshot facts, expected questions, citations, unanswerable and injection cases.
- **P2 prerequisite (not provided):** sufficient lawful de-identified history, reviewer-labelled assessment examples if evaluation metrics are desired, provenance and leakage audit.

No dataset was acquired, cleaned, split or measured in this documentation task. Any future dataset must have an approved manifest before training or external transmission.

---

## 13. Phase 15.1 Synthetic Data Foundation Implemented (2026-11-27)

- **Synthetic Datasets Generated & Validated (`ml/`):**
  - `small` profile: `100` NGOs, `193` projects, `293` grants, `600` receipts, `1,036` allocations, `3,934` expenditures (`288` superseded).
  - `large` profile: `1,000` NGOs, `5,000` projects, `10,000` grants, `20,000` receipts, `30,000` allocations, `108,064` expenditures (`8,064` superseded).
  - Synthetic PDFs & annotations (`ml/datasets/raw/documents/`): `100` watermarked PDFs (`31` invoice, `27` grant_agreement, `22` project_report, `20` payment_voucher) + `100` enriched annotations + `100` normalized grayscale PNGs.
  - Published-only public corpus: `25/40` published entries (`ml/datasets/processed/public_corpus/corpus.json`) + `200` Q&A cases (`askjanvishwas_qa.json`).
  - Leakage-verified `org-grouped` splits (`train`/`val`/`test`) and `template-grouped` document splits, tracked via SHA-256 manifests (`ml/datasets/manifests/manifest_*.json`).
- **Real-Data Gate:** Processing real NGO data remains **BLOCKED** pending `D-17`–`D-21`.

---

## 14. Phase 15.4 Public Knowledge Corpus & V2 Q&A Dataset (2026-11-29)

- **Versioned Published-Only Corpus (`corpus_builder.py`, `PUBLIC_CORPUS_MANIFEST.json`):** Builds `262` provenance-bound chunks across `24` published synthetic NGOs while strictly excluding `6` non-published control profiles (`draft`, `submitted`, `returned`, `approved`, `superseded`, `retracted`), private fields, and raw vouchers.
- **AskJANVISHWAS V2 Evaluation Dataset (`ml/datasets/evaluation/askjanvishwas_v2.json`):** `360` labeled queries covering `17` intents, Golden `12L/10L/7.6L` checks, EN/HI/MR queries, disambiguation pairs, explicit zero vs missing, private/SQLi/injection probes, and retraction consistency.

---

## 15. Phase 16 External Source Verification & Data Hygiene (2026-12-02)

- **Zero Unauthorized Acquisition Policy Reinforced:** Official portal discovery confirms `ngo_darpan`, `fcra_online`, `pfms`, and `e_anudaan` expose no open public APIs; TrustSetu360 strictly prohibits automated scraping or credential stuffing.
- **Ingestion & Scrubbing Controls (`modules/integrations/validation/external_validator.py`):** Synthetic/authorized external JSON payloads require strict schema validation, `Decimal(18,2)` quantization, magic-byte + SHA-256 verification before MinIO document ingestion, and automatic redaction of PAN, 12-digit Aadhaar-like IDs, IFSC, bank accounts, and secret tokens (`sanitize_external_summary_dict`, `scrub_text_pii`).
- **Provenance Separation:** Automated integration observations persist strictly as `API_RETRIEVED` (`is_synthetic` flagged) and NEVER overwrite authoritative `grants`, `funding_receipts`, or `expenditures` or alter manually reviewed `REVIEWED_FOR_CONSISTENCY` records.
