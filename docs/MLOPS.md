# MLOPS.md — AI Deployment, Quality Monitoring and Rollback

**Project:** TrustSetu360 × JANVISHWAS · **Version:** 1.0 · **Status:** Post-MVP operational design only; no model has been deployed

## 1. Operating principle

The MVP requires no ML serving and must function without AI infrastructure. Use the existing approved backend/runtime, PostgreSQL, private object storage, CI, container configuration and logging. `ARCHITECTURE.md` and actual repository configuration remain to be inspected before implementation. Do not introduce Kubernetes, MLflow, Airflow, Kafka, GPUs, a vector database, microservices or a dedicated monitoring stack merely because they are common in MLOps.

## 2. Capability lifecycle by priority

| Capability | Development | Deployment | Monitoring |
|---|---|---|---|
| GrantTrace and data validation | Deterministic tests; versioned rules | Already part of P0 backend | Rule runs, errors, exact arithmetic |
| ExplainMyAlert | Template and fixture tests | Existing finding read flow, P1 presentation | Source-match errors, omissions, reviewer feedback |
| ProofExtract | Bounded CPU parser/OCR validation | Optional P1 module in backend | Field correction, abstention, OCR errors/latency |
| AskJANVISHWAS | Public snapshot answer benchmark | Optional P1 backend feature | Citation, missingness, accuracy, latency and cost |
| AnomalyLab | Offline approved research only | **Not production served by default** | Dataset/model evaluation reports |

## 3. Environment and artifacts

- **Development:** Synthetic/local authorized files and gold cases only; no production NGO documents.
- **Test/staging:** Reproducible fixtures and private approved evaluation material; secrets separated from local development.
- **Controlled pilot:** Only after privacy, authorization, provider, retention, rollback, budget and operations approvals.
- **Artifact source:** Versioned model/parser/preprocessing configuration and immutable checksum, stored in a private approved location. Avoid committing private model weights or datasets to public source control.
- **Model registry:** A manifest plus existing storage is sufficient initially; no registry service required.
- **Model artifact loading:** Verify checksum, approved model ID/version, dependencies and input schema. Avoid loading arbitrary untrusted serialized executable objects.

## 4. Version and provenance manifest

An artifact must have:

| Attribute | Meaning |
|---|---|
| `artifact_id` / version | Unique immutable deployment candidate |
| `task` | OCR, public answer, or offline P2 model |
| `source_commit` | Code revision |
| `artifact_checksum` | Integrity validation |
| `preprocessing_version` | Training/inference feature contract |
| `dependency_lock_version` | Reproducible environment |
| `training_data_manifest` | Only for actually trained models; privacy-safe pointer |
| `config_and_seed` | Training or inference configuration |
| `eval_report` | Real evaluation artifact and limitations |
| `approver` | Authorized release sign-off |
| `rollback_target` | Last known-good version or disabled mode |

For a pretrained hosted model, record provider/model version, safety policy, data-processing terms, API version and behavior regression suite. Do not claim provider internals are reproducible.

## 5. Lightweight CI/CD quality gates

### Pull request

1. Lint, format and type-check changed modules.
2. Run PDF/parser validation and schema/property tests where relevant.
3. Run deterministic finding golden-case tests.
4. Run API contract and negative authorization tests (cross-NGO, revoked user, unpublished public data).
5. Run prompt-injection and citation regression tests for any LLM-enabled path.
6. Check secrets and dependency vulnerabilities using existing approved tooling.
7. Review new dependencies and model licenses.

### Release promotion

- Baseline comparison completed on a fixed, versioned gold set.
- No regression in exact numeric/citation/source consistency or authorization.
- Performance/cost resource measurements within approved pilot budgets.
- Model/engine version pinned and checksum verified.
- Feature can be disabled independently without breaking P0.
- Rollback procedure tested in staging.
- Human Product Owner/security approval for new provider/data uses or high-impact changes.

Do not promote experiments using synthetic anomaly fixtures alone as evidence of real-world fraud detection.

## 6. Runtime and resource management

- Prefer small CPU extraction tasks with page/pixel/time/memory limits. Avoid large batch OCR inside ordinary request loops if p95 response time is unacceptable; add bounded background processing only after observed need and approved persistence contract.
- Reuse the existing backend service for deterministic explanations and public exact retrieval.
- Hosted LLM is optional; set server-side timeout, token caps, concurrency caps, retry budget and per-environment cost ceiling. Never use an external provider by default just because credentials are present.
- GPU is not required for initial deterministic, OCR or Isolation Forest research. Reconsider only after a measured, approved workload.
- No online model training, autonomous retraining or direct model updates from public user messages.

## 7. Monitoring and dashboard signals

Use existing structured logs/monitoring. Avoid raw private texts, prompts, scanned pages, personal data and secret values.

| Area | Signals | Potential action |
|---|---|---|
| Availability | AI route errors, model loading failures, dependency failures | Disable optional feature; use manual/template fallback |
| Extraction | Parser/OCR errors, unsupported files, p50/p95 latency, memory peaks | Improve parser, reduce caps, human fallback |
| Extraction quality | Field correction rate on consented evaluations; manual edit time | Reassess OCR/model on a new approved gold set |
| Explanations | Numeric mismatch, missing source IDs, unsupported-claim test failures | Block rollout or revert template version |
| Public answers | Answerable/abstention mix, citation validity, version mismatch, injection alarms | Disable LLM layer; deterministic lookup/abstain |
| Model cost | Provider requests, input/output tokens, spend vs budget | Enforce budget cap; fallback/stop |
| Research drift | Amount/category distributions, unknown-category rate, missingness, alert volume | Re-evaluate offline; no automatic retraining |

All metrics must be interpreted in context. A change in request mix or NGO reporting period can resemble data drift without evidence that the model is wrong.

## 8. Data/model drift policy

- **P1 OCR:** Monitor document type, language, scan quality, field missingness and correction rates in a privacy-safe way. New document sources trigger targeted reevaluation, not blind retraining.
- **P1 Q&A:** Monitor changes to approved public facts, publishing/retraction, question types, answer coverage and citation failures. No model drift claim without a labelled benchmark.
- **P2 AnomalyLab:** Compare train and current cohorts by category, amount, project duration, source completeness and alert prevalence. Drift triggers offline review and possible dataset redesign. No live detection SLA or automatic score calibration.
- Approved retraining requires lawful new data, frozen evaluation protocol, independent comparison and release approval. Until then keep current version or disable scoring.

## 9. Failure and safe fallback table

| Failure | User-visible result | Data integrity |
|---|---|---|
| OCR cannot parse | 'Unable to extract reliably; enter details manually' | No financial write |
| OCR timeout/memory limit | Processing failure; retry only through bounded path | Original document preserved |
| Source record inaccessible | Deny or insufficient evidence | No unauthorized read |
| Explanation validation fails | Original deterministic rule details or unavailable | No fabricated claim |
| LLM unavailable | Structured public lookup or abstain | No change to public snapshot |
| Retraction during inference | Reject current answer; refresh scope | No stale public source exposure |
| Model checksum/version mismatch | Do not load artifact; disable optional module | P0 stays operational |
| P2 experiment fails | Mark experimental run failed and preserve report | No live review/financial effect |

## 10. Incident response and rollback

1. Detect via failed invariant, quality gate, privacy event, rate/cost overrun or dependency alert.
2. Disable the affected optional AI capability through approved server-side config or release rollback; preserve P0 finance, reviews, publication and document access.
3. Stop further sensitive provider transmission if privacy/security approval is in question.
4. Preserve safe request IDs, component versions and non-sensitive diagnostic metadata.
5. Identify affected responses/sessions and determine whether publication or authorization changes require cache invalidation.
6. Roll back to last approved version or to deterministic/manual fallback.
7. Rerun exact numeric, citation and permission regression suites.
8. Record incident root cause and recovery action; reenable only after sign-off.

Artifact rollback must consider preprocessing version compatibility. Do not use an older model with a newer incompatible feature contract.

## 11. Secrets, privacy and audit

- Keep provider/storage/database credentials server-side in existing approved secret configuration.
- Apply role and tenant authorization before retrieval and before any inference call.
- Use limited retention and least privileges for evaluation datasets and outputs.
- Prevent training on real NGO submissions by default; require explicit lawful permission.
- Screen document content for prompt injection; no AI component receives privileged arbitrary tooling.
- Human confirmation remains necessary for ledger mutation, reviewer decisions and disclosure approval.
- Preserve source and processing versions; an OCR result is not verified evidence.

## 12. Operations runbook and minimum readiness checks

Before P1 release, verify: startup with AI disabled; startup with approved parser; model/artifact checksum failure; insufficient resource limit handling; provider unavailable; rate limiting; revoked access; stale public snapshot/retraction; numeric/citation mismatch; clean rollback; no exposure of raw prompts or secrets. Record observed results in deployment notes; none have been measured during this task.

## 13. Cost and capacity decisions awaiting approval

Supported file/page sizes; predicted traffic; CPU allocation; OCR concurrency; provider choice and data jurisdiction; per-day/per-month token/spend cap; latency SLO; retention periods; allowed languages; drift escalation owner; training-data license and dataset rights; maintenance budget and rollback authority. Avoid selecting hard numeric thresholds without representative workload measurements.
