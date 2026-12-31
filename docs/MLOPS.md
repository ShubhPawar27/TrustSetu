# MLOPS.md — AI Deployment, Quality Monitoring and Rollback

**Project:** TrustSetu360 × JANVISHWAS · **Version:** 1.2 · **Status:** Phase 15.2 ProofExtract (`PROOFEXTRACT_EXPERIMENT_MANIFEST.json`) & Phase 15.3 ExplainMyAlert (`EXPLAINMYALERT_EXPERIMENT_MANIFEST.json`, `PROMPT_CHECKSUM=7859b7aa...`) recorded; ProofExtract & live LLM inference remain disabled/gated pending `D-17`–`D-19`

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

---

## 14. Phase 15.1 Implementation Alignment (2026-11-27)

- **Lightweight Manifest Registry & Tracker:** Implemented without MLflow/Airflow in `ml/src/ml/registry/manifest_registry.py` (`ml/registry/registry_index.json`), `ml/src/ml/experiments/tracker.py`, and `ml/src/ml/evaluation/mlops_metrics.py`.
- **CI Security Scanning Approach:** Added `.github/workflows/security_scan.yml` (Ubuntu runner for `gitleaks`, `semgrep`, `pip-audit`, `npm audit`, and `trivy`) to cover scanners unavailable on local Windows host.

---

## 15. Phase 15.4 AskJANVISHWAS Model & Index Lifecycle Governance (2026-11-29)

- **ONNX Artifact Integrity & Zero PyTorch Footprint:** `ml/requirements.txt` & `ml/requirements.lock` pin `fastembed==0.9.1` reusing CPU `onnxruntime==1.32.0`. Cached ONNX weights are tracked by SHA-256 in `ml/artifacts/askjanvishwas/model_manifest.json` (`verify_model_manifest_checksums()`) and vector index dumps verify SHA-256 (`LocalCosineVectorIndex.load`).
- **Cache/Index Invalidation & Rollback:** `disclosures/publication_service.py` invalidates `AskJanvishwasIndexManager` synchronously on snapshot publish and retract; optional LLM RAG falls back to deterministic answers (`ASKJANVISHWAS_LLM_ENABLED=False` default) and production rollout is fail-closed (`503` when `ASKJANVISHWAS_ALLOW_IN_PRODUCTION=False`).

---

## 16. Phase 15.6 Complete MLOps Engineering Alignment (2026-11-30)

- **Modular MLOps Package (`ml/src/ml/mlops/`):** Implements `ExperimentTrackerV2`, `DatasetRegistry`, `LocalPrivateArtifactStore` / `MinIOArtifactStore`, `ModelRegistry` (9-state lifecycle + append-only `lifecycle_events.jsonl`), `evaluation_gates.py` (`ml/configs/release_policies/*.json`), `PromotionManager`, `ControlledModelServer` (circuit breaker + deterministic fallback), `RollbackManager`, bounded-cardinality Prometheus `MlopsMetricsCollector`, `DriftDetector` (PSI/KS/JSD/Wasserstein), `AlertManager`, `RetrainingPipeline` (`auto_retrain_enabled=False`, `auto_promote_enabled=False`), `RetentionManager`, and `BackupRestoreManager`.
- **Governance & CI/CD:** `.github/workflows/ai_mlops_ci.yml` runs ML/MLOps tests, `mlops_cli verify-registry`, and `scripts/security_check.py`. `D-17`–`D-22` remain Pending; production promotion is fail-closed (`PromotionDeniedError`).


## Phase 15.7 configuration correction, verification pending

## Phase 15.7 MLOps Concurrency, Hash Chaining & PostgreSQL Registry (2026-12-02)

- **Dependency & Lockfile Repair:** Added `PyYAML>=6.0,<7.0`, `scipy>=1.13.0`, `filelock>=3.16.0`, `psycopg[binary]>=3.2.0`, and `prometheus-client==0.26.0` to `ml/requirements.txt` and `ml/requirements.lock`.
- **Reentrant Cross-Process Locking & Hash Chaining (`ml/src/ml/mlops/io_utils.py`):** Replaced naive JSON writes with `atomic_write_text()`, cross-thread/cross-process `lock_for()` (`threading.RLock()` depth counter + `FileLock` preventing self-deadlocks across `RollbackManager` -> `ModelRegistry.transition_state`), and `prev_event_sha256` -> `event_sha256` chaining on `lifecycle_events.jsonl` (`verify_event_chain()`).
- **PostgreSQL Transactional Model Registry (`0013_model_registry.py` & `ai_governance/registry_repo.py`):** Pessimistic `SELECT ... FOR UPDATE` rollbacks, pre-rollback SHA-256 verification, immutable trigger `ml_events_immutable`, and automatic `AskJanvishwasIndexManager.invalidate_all()` on `askjanvishwas*` rollback.
- **Verification:** `ml/tests` **121/121 passed** (`test_mlops_phase15_7_concurrency.py` `2/2`, `test_mlops_phase15_6.py` `7/7`), `mypy ml/src/ml/mlops` **0 issues in 21 files**, live `MinIOArtifactStore` test `PASSED`. `D-17`–`D-22` remain Pending (`auto_retrain_enabled=false`, `auto_promote_enabled=false`, `Production AI: NO-GO`). See `../PHASE_15_7_COMPLETION_REPORT.md`.

---

## Phase 16 External Integration Operational Telemetry & Governance Boundary (2026-12-02)

- **Separate Bounded Monitoring Channel:** External provider sync counts, average latencies, webhook verification counts, and notification outbox statuses expose cleanly via `/api/v1/admin/integrations/metrics` (`IntegrationTelemetry`) without polluting MLOps model-serving metrics or adding high-cardinality org labels.
- **No Unapproved AI Coupling:** Phase 16 integration flows remain strictly deterministic (`Decimal` comparisons & schema contracts) and preserve `D-17`–`D-22` `NO-GO` posture.
