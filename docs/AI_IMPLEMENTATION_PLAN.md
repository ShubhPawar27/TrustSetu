# AI_IMPLEMENTATION_PLAN.md — TrustSetu360 × JANVISHWAS

**Version:** 1.2 · **Status:** Phase 15.1–15.2 synthetic ProofExtract (`PROOFEXTRACT_ENABLED=False`) + Phase 15.3 deterministic ExplainMyAlert (`EXPLAINMYALERT_LLM_ENABLED=False`, `0012`) implemented; AskJANVISHWAS & AnomalyLab remain pending  
**Scope:** PRD P1 ProofExtract, ExplainMyAlert and AskJANVISHWAS; optional offline P2 AnomalyLab.  
**Execution rule:** Inspect actual source tree and all approved project docs before changing code. Implement in small, testable slices; no training or code changes until plan and data-use decisions are approved.

## 1. Prerequisites and source alignment

**Read source documents:** `PRD.md`, `DESIGN.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API.md`, `AGENTS.md`, optional `FEATURE.md`/`feature.md`, and the overall implementation plan. The PRD was directly inspected. The other primary technical documents were drafted in the conversation, but their repository files could not be found; `ARCHITECTURE.md` and source repository were not available. Verify actual file contents before implementation. A prior `AI_ML_DESIGN.md` and lowercase `feature.md` exist in a project kit and may serve as supporting context, subordinate to PRD.

**Foundation gate:** P0 roles/RLS, document versions, exact finance/reconciliation, findings, reviewer scope, public snapshots and publication approval must pass relevant acceptance tests before P1 inference touches those areas.

### Small-team implementation discipline

- Tasks should fit a focused change set with a direct, repeatable verification step.
- Backend authorization and source correctness precede frontend AI affordances.
- Reuse present modules and test tools; paths below are illustrative and must be aligned with `ARCHITECTURE.md`.
- Every new API must be recorded in `API.md`/OpenAPI; every new persistence field must be approved in `DATABASE.md` with migration and tenant-access tests.
- Record unexecuted tests and blocked tasks truthfully. No work is marked completed solely on the basis of a document or generated code.

## 2. Proposed minimal module layout

Use existing folder conventions. Where the earlier proposed FastAPI/React modular monolith is confirmed:

```text
services/api/src/trustsetu/
  modules/documents/          # existing private retrieval + version provenance
  modules/reconciliation/     # existing exact finding facts, not model logic
  modules/janvishwas/         # existing approved public snapshot retrieval
  modules/ai_assistant/       # bounded P1 coordinator + validation + adapters
  integrations/              # optional approved OCR / hosted LLM adapter
  tests/unit/                # parser, schema, templates, feature tests
  tests/integration/         # storage, auth, routing, publication
  tests/permission/          # cross-tenant, revoked, scope, injection tests
  tests/golden_data/         # versioned synthetic source/answer fixtures
apps/web/src/features/
  evidence/                  # extraction suggestion review in existing workflow
  reviews/                   # explanation in existing finding view
  janvishwas/                # published-fact Q&A, if P1 approved
```

No new `ai-service` microservice or deployed `/models/predict` public route. For optional P2 experiments, use an approved isolated research folder/artifact location rather than creating a production subsystem.

## 3. Ordered phases and independent tasks

### Phase A — Audit, contracts and approval gates (no code)

**Goal:** Confirm the exact AI scope and current implementation state.

| Task | Work | Files / modules | Dependencies | Tests / verification | Done when |
|---|---|---|---|---|---|
| A1 | Inventory actual code, P0 statuses, existing OCR/AI utilities and dependencies | Repository, lockfiles, existing tests | Access to repo | Baseline tests/build where available | Inventory exists without unrelated edits |
| A2 | Read/reconcile six authoritative docs and pending product decisions | Project documentation | A1 | Requirement-to-contract comparison | Conflicts and blockers recorded |
| A3 | Trace permissions: documents → findings → public snapshots | Auth, documents, review, janvishwas | A2 | Existing cross-NGO and unpublished-data tests | All AI source boundaries have verified owners |
| A4 | Approve provider/data/latency/license choices and gold-set plan | `MODEL.md`, `DATA_PIPELINE.md`, decision record | A2–A3 | Owner/security review | Written approval for affected P1 slice |

**Database/API changes:** None. **Gate:** Do not implement P1 while required P0 source authorization is unverified.

### Phase B — Reusable P1 AI boundaries (no model dependency)

**Goal:** Make future assistance consistent and secure using existing backend patterns.

| Task | Work | Files / modules | Depends on | Tests | Done when |
|---|---|---|---|---|---|
| B1 | Define typed AI suggestion/answer/abstention schemas | Existing backend schemas or `modules/ai_assistant/` | A | Unit schema validation, decimal/date/null cases | Invalid/unexpected fields rejected |
| B2 | Add permission-scoped source resolver adapters | Existing authorization, document/public snapshot services | B1 | Cross-tenant, reviewer scope, unpublished, revoked tests | No unauthorized source bytes/facts returned |
| B3 | Add safe processing limits and structured error mapping | Existing config/errors/logging | B1 | Too-large/timeout/malformed/input tests | Safe errors; no secrets or raw private text logged |
| B4 | Prepare versioned synthetic/approved gold fixtures and provenance manifest | Existing tests/fixtures and dataset docs | A4 | Re-run fixtures, checksum consistency | Baseline inputs reproducible |

**Database changes:** None. **API changes:** None unless an approved P1 route is being implemented. **Gate:** B1–B4 tests pass.

### Phase C — ExplainMyAlert (P1, deterministic first)

**Goal:** Improve finding comprehension without generative dependence.

| Task | Work | Files / modules | Depends on | Tests | Done when |
|---|---|---|---|---|---|
| C1 | Map every rule code to exact, neutral explanation template | `modules/reconciliation/`, `modules/ai_assistant/` | B; P0 findings | Golden rule/value/source match | Template matches stored evidence exactly |
| C2 | Expose explanations through current authorized finding detail | Existing `GET /organizations/{org_id}/findings/{finding_id}` response/service | C1 | API contract, owner/reviewer negative permissions | No unauthorized link or field returned |
| C3 | Render calculation, evidence references and limitations in reviewer/NGO existing view | Existing reviews UI | C2 | Component accessibility, missing-evidence states | User can trace finding to original rule/records |
| C4 | Compare comprehension to rule-details baseline if representative reviewers available | Evaluation notes | C3 | Documented, measured task assessment | Result reported without invented improvement |

**Database changes:** None. **API:** Existing finding detail, no new model route. **Gate:** All golden arithmetic and scope tests pass.

### Phase D — ProofExtract baseline (P1)

**Goal:** Deliver source-traceable field suggestions that cannot write finance data without human approval.

| Task | Work | Files / modules | Depends on | Tests | Done when |
|---|---|---|---|---|---|
| D1 | Evaluate/native-parse authorized small text PDFs with page tracking | Document resolver + `ai_assistant` parser | B; P0 documents | Golden PDFs, malicious/corrupt PDF, page reference | Correctly labelled candidate source |
| D2 | Implement deterministic field candidate normalization and warnings | Candidate parser/typed schema | D1 | Dates, INR amounts, multiple totals, null values | No fabricated fields/zeros |
| D3 | Add bounded CPU OCR fallback for image/scanned pages | Approved OCR adapter | D1, OCR license/security approval | Scan/rotation/low quality/timeout/memory tests | Safe suggestions or manual fallback |
| D4 | Add proposed authorized extraction endpoint | API routes, OpenAPI, config | D2–D3, `AI_API.md` sign-off | 401/403/404/413/415/422/429/503 tests | Endpoint returns candidates only |
| D5 | Add review/edit/confirm UI reusing existing expenditure workflow | Existing evidence/expenses components | D4 | Human edit, reject suggestion, accessibility, no auto-save | Confirmed user submits via existing finance API |
| D6 | Benchmark correction burden with consented gold examples | `MODEL.md` evaluation report | D5 | Field accuracy and correction measurements | Results measured/qualified; owner quality gate |

**Database:** Reuse immutable `document_versions`, `evidence_links`, `expenditures`, `audit_events`; no new table for synchronous suggestions. Async processing or persistent extraction history requires explicit schema/API approval. **Gate:** Manual entry works when OCR is disabled or fails, and suggestions can never directly mutate ledger.

### Phase E — AskJANVISHWAS structured answers (P1)

**Goal:** Answer approved public questions with exact source citations or abstention.

| Task | Work | Files / modules | Depends on | Tests | Done when |
|---|---|---|---|---|---|
| E1 | Define supported public question intents + gold answer/abstain cases | Q&A schema, fixture set | B; P0 publication | Question taxonomy/gold schema review | Scope approved, sources known |
| E2 | Implement exact current-public-snapshot resolver | `modules/janvishwas/` read model | E1 | Published/unpublished/retracted/superseded tests | No private or stale facts retrieved |
| E3 | Implement structured intent lookup + deterministic answer templates | `modules/ai_assistant/` | E2 | INR numbers, periods, missingness, citations | Answer/citations exact or abstain |
| E4 | Add rate-limited proposed public question endpoint | API routes/OpenAPI | E3, API approval | Schema, rate, invalid input, abuse and timeout tests | Endpoint exposes only approved snapshot |
| E5 | Add accessible optional Q&A panel to JANVISHWAS | Existing public UI | E4 | Accessibility, loading/empty/errors | Public users see cited answer/limits |
| E6 | Benchmark baseline accuracy, abstention, citation correctness | Eval report | E5 | Frozen gold Q&A suite; red-team cases | Acceptable measured quality; no unsupported claims |

**Database:** None; reuse `public_snapshots` and `public_snapshot_items`. **API:** Proposed `POST /api/v1/public/ngos/{org_id}/questions`. **Gate:** Correct public status and zero unauthorized disclosure in tested cases. No LLM or vector DB needed for this first iteration.

### Phase F — Optional pretrained LLM / retrieval enhancement (conditional P1)

**Entry condition:** Phase E baseline has documented coverage failures for important approved question types; privacy, cost, provider, source handling, model and release benchmark have owner approval.

| Task | Work | Files / modules | Depends on | Tests | Done when |
|---|---|---|---|---|---|
| F1 | Compare exact/lexical baseline with approved pretrained LLM phrasing on identical gold set | Evaluation adapter only | E6 and approvals | Relevance, groundedness, cost, latency | Improvement evidenced, not assumed |
| F2 | If needed, implement approved public text chunk/retrieval with snapshot-version metadata | Public retrieval adapter | F1 | Recall@K, MRR/NDCG, publication filters | Cited chunks map to current public source |
| F3 | Implement strict input/output guard, numeric/citation verification, prompt-injection boundary | AI adapter/service | F1–F2 | Malicious doc/questions, unsupported facts, retraction mid-request | Unsupported outputs discarded/abstained |
| F4 | Add server-side provider budget and fallback | Existing backend configuration | F3 | Provider down, quota, timeout, secrets check | P0 and structured Q&A work when provider fails |

**Database/API:** Prefer no new tables/endpoints. Do not add embeddings, vector indexes or generic agent tools without a measured retrieval gap and a separate approved design. **Gate:** No regression in factual precision, source correctness, privacy or cost budget versus Phase E.

### Phase G — Offline AnomalyLab feasibility (P2, conditional)

**Entry condition:** Owner approves data rights, representative history, split methodology and reviewer labelling/measurement. Without these, produce a research feasibility report rather than train a model.

| Task | Work | Files / modules | Depends on | Tests | Done when |
|---|---|---|---|---|---|
| G1 | Data eligibility/consent and feature schema audit | `DATA_PIPELINE.md`, research fixtures | A; approved data | Leakage, rights, nulls, duplicates | Dataset/limits manifest approved |
| G2 | Implement train-only preprocessing and split by time/group | Offline research code location | G1 | Unit split/leakage/schema tests | Deterministic compatible features |
| G3 | Benchmark existing rules and median/MAD baseline | Offline experiment | G2 | Fixed fixture results, reviewer burden | Baseline measured and documented |
| G4 | Conditionally fit Isolation Forest with small bounded configuration search | Offline experiment | G3 | Fixed seed, model checksum, holdout integrity | Repeatable experimental artifact |
| G5 | Evaluate against same alert budget, where labels exist | Research report | G4 | Precision@K, FP/100, holdout and subgroup checks | Report clearly distinguishes labelled vs unlabelled measures |
| G6 | Decide retain-as-research or propose separately approved product change | Owner review | G5 | Documentation gate | No production scoring by default |

**Database/API:** None for MVP; no live scoring route. **Gate:** Synthetic benchmark never described as fraud detection accuracy.

### Phase H — Integration, release and rollback readiness

**Goal:** Verify optional AI features cannot degrade security, core accounting or publication.

| Task | Work | Files / modules | Depends on | Tests | Done when |
|---|---|---|---|---|---|
| H1 | Integrate P1 UI → authenticated/public API → services | Existing frontend/backend | Completed approved P1 phases | End-to-end review, auth, disclosure, citation | User journeys verified |
| H2 | Check run-time caps, logs, provider failures and fail-closed behavior | Config, ops, tests | H1 | Timeout, checksum, quota, secret redaction | Core P0 unaffected on AI failure |
| H3 | Compare results against frozen gold suites | Evaluation documents | H1 | Golden numeric and source tests, field/answer metrics | Measured acceptance report signed |
| H4 | Test disable/rollback and cache retraction | Deployment config | H2 | Disable model, rollback, retraction, role revoke | No stale secret/public data exposure |
| H5 | Update documentation and record release decisions | `MODEL.md`, `AI_API.md`, `MLOPS.md`, project docs | H1–H4 | Diff and contract audit | Approved, scoped release notes |

**Database/API:** Only changes explicitly required by approved earlier P1 tasks. **Gate:** Reproducible staging checks and documented sign-off before real pilot use.

## 4. End-to-end dependency map

```mermaid
flowchart LR
 A[A Audit & approvals] --> B[B Shared scoped contracts]
 B --> C[C Deterministic explanations]
 B --> D[D OCR suggestions]
 B --> E[E Public structured Q&A]
 E --> F[F Optional LLM/RAG]
 A --> G[G Optional offline P2]
 C --> H[H Integration/release]
 D --> H
 E --> H
 F -.-> H
 G -.-> H
```

P0 authentication, private evidence, finance/reconciliation, reviewer scope, and public snapshot safety are mandatory dependencies for the relevant tasks above. D and E may be developed in parallel only after B and their data/permission gates pass.

## 5. Common acceptance rules

- Every suggestion/answer carries source/version context or abstains.
- Every numeric statement matches exact authorized facts.
- No automatic ledger write, case decision, grant rejection or publication from AI.
- No NGO 'fraud' or 'trustworthiness' output.
- No private prompt, document text, tokens or keys in ordinary logs.
- Every changed endpoint has 401/403/404/422/429/503 and scope tests as applicable.
- All public answers use the **current** approved publication state, including after retraction.
- Report p50/p95 latency and provider cost only after measuring representative traffic; record unrun tests explicitly.
- Maintain manual/deterministic fallback and a tested disable switch.

## 6. Risk register

| Risk | Mitigation | Blocker? |
|---|---|---|
| Core P0 security/publication not finished | Finish P0 and authorization tests before AI retrieval | Yes |
| `ARCHITECTURE.md`/repository not accessible | Inspect exact architecture before choosing dependencies or paths | Yes for implementation |
| No lawful private invoice dataset | Use synthetic technical fixtures; do not claim accuracy; seek permission | Yes for real-data benchmark |
| Unrepresentative P2 data/labels | Stay with rules; postpone training | Yes for P2 model claims |
| OCR misreads amounts/dates | Exact typed validation, source page and human confirmation | Controlled |
| LLM hallucination or prompt injection | Structured baseline, strict scope, citation/numeric checker, abstain | Controlled, must test |
| Leakage via public retrieval/cache | Current snapshot allowlist, retraction/version checks | Yes for release |
| Hosted provider privacy/cost | Local/simple first, opt-in provider, budget and retention review | Yes for provider |
| AI over-engineering | No microservice, model registry service or vector DB by default | Preventable |

## 7. Approval decisions

1. Confirm architecture, repository structure and current P0 completion status.
2. Approve OCR engine/license, data processing method and resource caps.
3. Approve access to evaluation documents and retention policy.
4. Decide which P1 assistance features are prioritized and their quality/latency targets.
5. Approve the public Q&A taxonomy and data-use contract.
6. Approve any hosted LLM separately with provider/data transfer/secret/cost controls.
7. Approve persistent extraction jobs and associated schema/API migrations only if needed.
8. Approve representative P2 data, labels and release gate; absent approval keep offline/no training.

## 8. Recommended first task

**Task A1 — Read-only repository and document audit.** Inspect the actual Git state, `PRD.md`, `DESIGN.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API.md`, `AGENTS.md`, any `FEATURE.md` and implementation plan; list already-implemented P0 services, source-authorization paths, tests, available real/synthetic datasets and unresolved choices. **Do not modify code, download model weights, send data to an external AI provider or train models.** Deliver an evidence-backed inventory and recommend the smallest independently testable next task.

---

## 9. Phase 15.1 Execution Update (2026-11-27)

- **Tasks A1–A3 & B4 Completed (Offline Synthetic Foundation):** Created isolated `ml/` Python 3.13 package (`ml/pyproject.toml`, `ml/requirements.lock`), canonical Pydantic contracts, seeded synthetic financial & PDF generators (`1,000` NGOs / `108,064` expenditures in `large`, `3,934` in `small`, `100` watermarked PDFs + annotations), financial/document preprocessors, 12-feature `FeatureEngineer`, `OrgGroupedSplitter`/`DocumentTemplateSplitter` (zero leakage), evaluation datasets & metric suites, and CLI pipeline (`python -m ml.scripts.pipeline`).
- **Remaining Gates:** Production `services/api/modules/ai_assistant/` endpoints (`B1`–`F4`), real NGO data processing, model training, and OCR/LLM provider configuration remain **NOT IMPLEMENTED / BLOCKED** pending Phase 15.2+ and `D-17`–`D-21` governance sign-offs.

---

## 10. Phase 15.4 Execution Update — AskJANVISHWAS (2026-11-29)

- **Tasks `E1`–`E6` / `F2`–`F4` Completed (Deterministic + Hybrid CPU ONNX Baseline; Optional LLM `BLOCKED / NOT_RUN`):** Built `ml/src/ml/retrieval/` (`360`-case eval dataset, `BAAI/bge-small-en-v1.5` & `paraphrase-multilingual-MiniLM-L12-v2` ONNX CPU benchmarks, BM25 + RRF hybrid retrieval, grounding/retraction validators), `services/api/src/trustsetu/modules/askjanvishwas/`, publication/retraction invalidation hooks, and `apps/web/src/features/askjanvishwas/` citizen UI (`/ask` and NGO profile Q&A).
- **Deferred / Blocked:** Optional Live LLM phrasing benchmark (`Experiment E`) stays `BLOCKED / NOT_RUN` pending `D-19`/`D-20`; Phase `G` (`AnomalyLab`, Phase 15.5) remains unstarted.


---

## Phase 15.7 Execution Record (2026-12-02)

- **Completed:** Full-stack integration across `ai_governance`, `proofextract`, `explainmyalert`, `askjanvishwas`, `mlops`, approved P1 milestones (`0014`) + CSV/JSON exports (`modules/reporting`), `/admin/ai-ops` UI, concurrency & hash-chain hardening, Windows `SelectorEventLoop` Uvicorn fix, and full E2E / DR / clean-install / Edge CDP testing (`121/121` ML, `235/235` backend, `53/53` Vitest, `10/10` live API, `7/7` security).
- **Production Gate:** `D-17` through `D-22` remain **Pending (`NO-GO`)**. Phase 16 has not been started. See `../PHASE_15_7_COMPLETION_REPORT.md`.
