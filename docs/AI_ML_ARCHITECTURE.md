# AI_ML_ARCHITECTURE.md — TrustSetu360 × JANVISHWAS

**Version:** 1.3 · **Status:** Phases 15.1–15.4 implemented (production/LLM gates `D-17`–`D-20` pending) + Phase 15.5 AnomalyLab offline synthetic research (`exp_15_5_001`, isolated in `ml/`, `D-21` pending) · **Date:** 30 November 2026  
**Scope:** P1 assistance and optional P2 research. P0 remains fully operational without AI.  
**Source of truth:** `PRD.md` for product scope; `ARCHITECTURE.md`, `DATABASE.md`, `API.md`, `DESIGN.md`, `AGENTS.md` for their respective domains.

## 1. Evidence and design status

The attached `PRD.md` was inspected. A prior `feature.md` and `AI_ML_DESIGN.md` from the JANVISHWAS project kit were also inspected as supporting material. `DESIGN.md`, `DATABASE.md`, `API.md`, `AGENTS.md` and an implementation plan have been drafted in this conversation but were not available as repository files for direct verification. `ARCHITECTURE.md` and an application code repository were **not available** in the inspected workspace. Consequently, module paths, libraries and endpoints here are proposals requiring reconciliation with the actual repository; no application code has been changed and no model has been trained or evaluated.

**Source precedence:** The uploaded PRD defines P0/P1/P2. Some broader project-kit ideas (narrative drafting, private assistant, translation, standalone disclosure-gap model) are not independently approved P0/P1 requirements. Do not implement them based solely on that kit.

## 2. Problem-to-solution map

| Product problem | Required behavior | Best first solution | Priority | ML needed? |
|---|---|---|---|---|
| Financial totals and mismatches | Exact, reproducible calculations | Versioned deterministic `GrantTrace` rules | P0 | No |
| Invalid/duplicate CSV rows | Validate and prevent corrupt imports | Typed validators, hashes, scoped duplicate heuristics | P0 | No |
| Explain why a finding exists | Show rule, calculation, sources, uncertainty | Deterministic explanation templates | P0 foundation; P1 UX | No initially |
| Invoice/voucher data entry | Suggest fields from PDFs/scans, with page provenance | PDF text extraction; OCR fallback; structured rules | P1 ProofExtract | OCR for scans; no custom training initially |
| Questions about published NGO data | Return cited, authorized answers or abstain | Structured public-snapshot lookup + templates; optional constrained pretrained LLM | P1 AskJANVISHWAS | Not for factual lookups; optional for language flexibility |
| Prioritize unusually shaped expenses | Study benefit over rules without fraud claims | Robust median/MAD baseline; conditional Isolation Forest | P2 AnomalyLab | Conditional research only |

**No predicted fraud probability, NGO trust score, official compliance decision, funding eligibility prediction or autonomous adverse action.** Unknown is not zero; NGO-submitted is not independently verified.

## 3. Recommended architecture

- **Application shape:** Existing FastAPI modular monolith, *if confirmed by* `ARCHITECTURE.md`. Put AI adapters behind ordinary backend services; do not create a new microservice or message broker solely for AI.
- **Core records:** PostgreSQL `organizations`, `document_versions`, `source_records`, `expenditures`, `rule_runs`, `findings`, `finding_records`, `review_cases`, `public_snapshots`, `public_snapshot_items`, and `audit_events` as defined in `DATABASE.md`.
- **Documents:** Existing private object storage only. Never persist private document text or embeddings into a publicly searchable index.
- **Model execution:** Small CPU-capable extraction or OCR locally where feasible. Optional hosted pretrained LLM only after privacy, provider and cost approvals. P2 experiments offline.
- **Registry:** Initially a versioned private model/artifact manifest in the existing artifact store or source-controlled, non-secret configuration with SHA-256 checksums. No new registry service.
- **Caching:** No AI cache by default. If justified by measurements, scope caches by organization/authorization and input/source version; invalidate on revoke/retraction. Prefer no caching of private generated responses.

### 3.1 End-to-end data flow

```mermaid
flowchart TD
  U[Public or authenticated user] --> FE[Existing web frontend]
  FE --> API[Versioned FastAPI routes]
  API --> AUTH[Authentication and operation-specific authorization]
  AUTH --> DOM[Existing domain service / AI orchestration]
  DOM --> RET[Permission-scoped records and private evidence]
  RET --> VAL[Input validation and source/version checks]
  VAL --> PRE[Text parsing, OCR or structured retrieval]
  PRE --> INF[Deterministic template or optional approved model]
  INF --> POST[Output schema, numeric and citation verification]
  POST --> GATE{Supported, authorized and safe?}
  GATE -->|Yes| RES[Source-labelled suggestion or answer]
  GATE -->|No| ABS[Abstain / actionable failure]
  RES --> API
  ABS --> API
  API --> FE
```

AI outputs never invoke funding decisions, publication approvals, case closure or expenditure writes. Those actions continue through their existing authorized endpoints with explicit human action.

## 4. Component responsibilities

| Component | Inputs | Outputs | Trust boundary |
|---|---|---|---|
| AI coordinator | Authenticated request + verified scope | Bounded task invocation | Never trusts client role claims |
| Document resolver | Document version ID | Authorized file bytes + metadata | Checks tenant, membership/reviewer scope; private storage |
| File guard | MIME, size, content | Allow/reject | Virus/content screening and resource caps |
| PDF/text extractor | Approved PDF | Text spans with page numbers | Document text treated as untrusted data |
| OCR adapter | Image/scanned PDF | Page text + confidence where provided | Versioned OCR engine; no authenticity inference |
| Field candidate parser | Text spans | Typed suggestions with provenance | No direct ledger mutation |
| Finding formatter | Finding, calculation, linked records | Deterministic readable explanation | Numeric values taken from domain records |
| Public snapshot resolver | Organization ID + current snapshot | Published facts only | Never queries private records on behalf of public caller |
| Optional LLM adapter | Minimal permitted facts + question | Draft answer | No privileged tools; provider privacy gate |
| Output validator | Candidate/answer + authorized source set | Accepted result or abstention | Exact numeric, scope and citation checks |
| Optional P2 experiment runner | Approved de-identified dataset | Evaluation and candidate rankings | Offline, research-only, no production decision writes |

## 5. ProofExtract workflow (P1)

1. Existing upload API stores the original privately and creates immutable `document_version` metadata.
2. Authenticated finance user requests extraction for an accessible version.
3. Backend checks supported file type, size, page count, authorization and processing budget.
4. Attempt native text extraction from digitally generated PDFs; use OCR only on pages that need it.
5. Normalize tokens into **suggestions**, not asserted accounting values: invoice reference, date, amount, optional vendor/description, document version, page and extraction method.
6. Validate formatting with typed schemas and reference the exact source page. Surface ambiguous or conflicting values as uncertain/needs review.
7. User confirms or corrects fields in the existing expenditure form; the ordinary expenditure API performs all financial and permission validation.
8. Link the exact document version as evidence through the existing evidence-link workflow. Do not label uploaded evidence 'verified'.

A synchronous bounded CPU extraction path is the simplest initial pilot. If testing shows requests must outlive HTTP timeouts, introduce a bounded background job and an approved persistence migration; do not create an unused queue preemptively.

## 6. ExplainMyAlert workflow (P1)

- Reuse existing findings and ruleset versions. Template fields: rule ID/version, observed amount, expected amount, delta, subject records, relevant date/period, available evidence and limitation.
- Validate each referenced record against the current caller's scope before returning it.
- Return the deterministic explanation with the existing finding detail or an approved extension; **do not require an LLM**.
- If LLM rephrasing is later evaluated, re-check every number and citation against the deterministic source; reject embellishment and revert to the template.
- Never infer intent, criminality, legal compliance or credibility of an NGO.

## 7. AskJANVISHWAS workflow (P1)

**First iteration:** Answer supported public factual questions using published snapshot facts, filtered by organization and reporting period, with typed query interpretation and templates. No vector database is necessary.

1. Verify the organization has a currently published snapshot.
2. Retrieve **only** approved `public_snapshots` and `public_snapshot_items`, using a server-controlled allowlist.
3. Interpret question type (funding, expenditure, projects, missing information, dates/sources); validate reporting period.
4. Resolve exact relevant facts; return source labels, publication date and limitations.
5. If facts are absent, ambiguous or outdated, **abstain** rather than manufacture a figure or zero.
6. Optionally use a hosted or local pretrained LLM to phrase an answer after evaluation justifies natural-language generation. Send the least data needed; never give it a database connection or broad tool permissions.
7. Validate amounts, citation references, source visibility and non-accusatory phrasing **after** generation. Recheck snapshot currentness before responding.

**Private assistance:** Not included in the first public-Q&A slice. It requires a separate approved scope and tests for tenant/grant/project/reviewer assignment filtering before any private document text is retrieved or indexed.

**RAG decision:** Start with exact structured lookup. Introduce lexical document retrieval only for approved searchable public text and only if answerable questions are missed. Add embeddings/vector indexing only after a measured retrieval benchmark shows need, and after permissions, deletion and cost have been designed. Do not use a separate vector database by default.

## 8. AnomalyLab research (P2, offline)

Goal: evaluate whether robust statistical signals and optionally `IsolationForest` prioritize unusual expenditure candidates better than existing deterministic rules under an explicit reviewer workload budget.

Input: authorized, de-identified expense data with organization/project/grant/category/date/amount provenance. Features may include log amount, within-category robust deviation, temporal spacing, transaction frequency, and approved allocation utilization. Exclude personal identities, unsupported NGO reputational proxies, outcome labels derived from future case decisions, and features unavailable at prediction time.

Workflow: dataset eligibility gate → frozen feature contract → temporal/group-aware split → deterministic rule baseline → median/MAD baseline → optional Isolation Forest → review-labelled assessment if available → error/false-positive review → owner decision. All experiments remain disconnected from production decisions. Synthetic anomalies validate the test harness, not real-world detection performance.

## 9. Training, inference and deployment boundaries

- P0: no model training or inference.
- P1 OCR: pretrained CPU tools or rule-based extraction; record engine/version. Custom fine-tuning only if a lawful annotated corpus and documented baseline gap justify it.
- P1 Q&A: no custom LLM training; optional approved pretrained provider after benchmark and privacy sign-off.
- P2: offline scikit-learn research on appropriately authorized data. No online retraining, automated promotions, or GPU requirement at inception.
- Reuse current build/deployment/CI setup. Deployment must fail closed if an optional model is misconfigured; core accounting and publication remain available.

## 10. Security, privacy and failure controls

- Resolve authorization **before** reading source text, downloading private bytes, generating embeddings or calling any model.
- Treat uploaded content and retrieved text as adversarial untrusted data; prompt text cannot override permissions or request privileged tools.
- Validate file magic type, page count, size, image dimensions, parsing time and model output schema; sandbox file parsers as appropriate to the approved deployment.
- Limit request sizes, tokens, concurrent OCR jobs and inference duration. Keep API keys and provider configuration server-side.
- Do not log original document text, raw prompts containing private content, credentials or personal identifiers. Log only permitted request IDs, version fingerprints, timings, counts and failure categories.
- On extraction failure, show manual entry; on Q&A failure, show a safe unavailable/insufficient-evidence response; on optional model failure, return deterministic source-backed content where possible.
- Publication retraction, access revocation or source invalidation must block subsequent retrieval; caches/indexes cannot keep authorizing stale records.
- Human approval remains mandatory for financial changes, review dispositions and public release.

## 11. Operational monitoring and versioning

Record within existing application logs or versioned experiment manifests: component/version, input/source fingerprint where safe, result type, parse failures, latency, CPU/memory, cost/tokens (if applicable), abstention rate, citation-validation failures and manually reviewed quality metrics. Do not create a new MLOps platform for these metrics.

Maintain reproducible offline model bundles with source revision, preprocessing contract, dependency versions, checksum, training data provenance, test report and responsible approver. An artifact is not deployable merely because its training script succeeded.

## 12. Integrations and documents

- Existing API authentication, finance/evidence services, PostgreSQL and private storage are the approved entry points; no direct public model endpoints.
- Proposed P1 endpoints and error contracts are specified in `AI_API.md`; they are **extensions**, not existing `API.md` contracts.
- Training and evaluation details: `MODEL.md` and `DATA_PIPELINE.md`.
- Lifecycle/rollback: `MLOPS.md`; implementation sequencing: `AI_IMPLEMENTATION_PLAN.md`.

## 13. Acceptance gates

1. Every P1 feature works only with correctly authorized, source-labelled inputs.
2. Extraction cannot write or replace ledger entries without a human using the existing finance workflow.
3. An explanation repeats the stored exact calculation and never invents support.
4. Every answer's cited facts exist in the currently approved public snapshot, or the service abstains.
5. Every required cross-tenant, revoked-access, unpublished-data and prompt-injection negative test passes.
6. P2 findings remain experimental; adoption requires evidence of benefit compared with simpler baselines.

## 14. Decisions requiring approval

Authentication/session architecture; actual repository paths; OCR engine/license and execution location; legal basis for document processing; provider and third-party retention policy; permitted AI inputs; maximum upload pages/size; operating budget and latency SLOs; whether P1 needs persistent processing jobs; public Q&A question taxonomy; optional generative model; private assistant scope; P2 dataset rights/labels and research acceptance gate.

---

## 15. Phase 15.1 Reconciliation (2026-11-27)

- **Core P0 Application:** `services/api/` and `apps/web/` operate with `AI_PROVIDER="disabled"` and `AI_API_KEY=""` (verified in Phase 14 & Phase 15.1).
- **Offline ML Data Engineering Foundation (`ml/`):** Isolated Python 3.13 CPU environment (`ml/requirements.txt`, `ml/requirements.lock`) implementing Pydantic contracts (`ml/src/ml/contracts/schemas.py`), seeded synthetic generators, preprocessing pipelines, 12-feature `FeatureEngineer`, `OrgGroupedSplitter`/`DocumentTemplateSplitter`, validation gate, evaluation metric suites, and local manifest registry (`ml/registry/`).
- **Model Training & Production Integration:** **Not implemented** in Phase 15.1; real NGO data processing remains **BLOCKED** pending `D-17`–`D-21`.

---

## 16. Phase 15.4 Reconciliation — AskJANVISHWAS (2026-11-29)

- **PostgreSQL & Vector Index Boundary:** Verified `postgres:16-alpine` provides `pg_trgm` without `pgvector`. Implemented `ml/src/ml/retrieval/` using CPU-only `fastembed==0.9.1` + `onnxruntime==1.32.0` (`BAAI/bge-small-en-v1.5` and `paraphrase-multilingual-MiniLM-L12-v2` with explicit L2 unit normalization), `BM25KeywordRetriever`, `LocalCosineVectorIndex`, and Reciprocal Rank Fusion (`rrf_k=60`).
- **Backend Boundary (`modules/askjanvishwas/`):** Exposes `POST /api/v1/public/ngos/{org_id}/questions`, `POST /api/v1/public/questions`, and `DELETE /api/v1/public/conversations/{id}` strictly over `PublicSnapshot WHERE status = 'published'` with synchronous invalidation hooks in `publication_service.py` and post-generation live snapshot DB verification before returning.
- **Governance:** Deterministic/hybrid answers run offline without external keys; optional LLM stays `DisabledProvider` (`Experiment E: BLOCKED / NOT_RUN`), and `APP_ENV="production"` fails closed (`503`) pending `D-19`/`D-20`.


---

## Phase 15.7 Integrated AI/ML Control Plane (2026-12-02)

- All four AI tracks (`ProofExtract`, `ExplainMyAlert`, `AskJANVISHWAS`, `AnomalyLab`) are unified under `ai_governance/policy.py` (`10` explicit `CapabilityId`s) and tracked in PostgreSQL `ml_model_versions` + immutable trigger-protected `ml_model_events` (`0013`) alongside reentrant `filelock` + SHA-256 hash-chained `ml/src/ml/mlops/io_utils.py`.
- `AnomalyLab` (`anomalylab_iforest` `15.5.0`) remains strictly offline-only (`anomalylab_offline` fails closed `503` in API runtime). Optional LLM providers remain disabled (`AI_PROVIDER="disabled"`) pending `D-19`. See `../FULL_AI_INTEGRATION_REPORT.md` and `../MODEL_RUNTIME_INTEGRATION_REPORT.md`.
