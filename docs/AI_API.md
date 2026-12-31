# AI_API.md — AI Assistance API Extension (Post-MVP)

**Project:** TrustSetu360 × JANVISHWAS · **Version:** 1.2 · **Status:** Phase 15.2 ProofExtract routes (gated `PROOFEXTRACT_ENABLED=False`) and Phase 15.3 ExplainMyAlert deterministic routes (`EXPLAINMYALERT_LLM_ENABLED=False`, `EXPLAINMYALERT_API_GUIDE.md`) implemented; AskJANVISHWAS not implemented  
**Contract precedence:** `API.md` defines base REST conventions and current P0 endpoints. This document defines only prospective **approved P1 extensions**, not replacements. Resolve differences against actual repository contracts before coding.

## 1. Scope

This document covers three PRD P1 capabilities: ProofExtract, ExplainMyAlert and AskJANVISHWAS. AnomalyLab is P2 **offline research** and has no public or protected model-scoring endpoint. Do not expose model artifacts, embeddings, provider tokens or unrestricted document retrieval.

## 2. Shared API conventions

- Base path: `/api/v1`.
- Transport: HTTPS, JSON except existing document upload/download (`multipart/form-data` or approved binary response).
- Identifiers: UUIDs; dates: `YYYY-MM-DD`; timestamps: UTC ISO 8601; financial amounts: decimal **strings** in INR.
- Success envelope: `data`, optional `meta`, `request_id` consistent with `API.md`.
- Error envelope: `error.code`, `error.message`, optional safe `error.details`, `request_id`.
- Use server-side session authentication and CSRF controls for state-changing authenticated requests in the cookie-based design; verify against final architecture.
- Each request must be bounded in size, time, source count and inference cost.
- Never return private `storage_key`, confidential source text, user credentials, model keys or unapproved internal record references.

## 3. P1 endpoint inventory

| Method | Proposed endpoint | Access | Purpose | MVP? |
|---|---|---|---|---|
| POST | `/organizations/{org_id}/documents/{document_id}/versions/{version_id}/extractions` | Authorized NGO Finance (own organization and version) | Generate extraction suggestions from existing private upload | No, P1 |
| GET | `/organizations/{org_id}/findings/{finding_id}` | Existing authorized NGO/reviewer scope | Reuse existing P0 finding detail to present deterministic explanation | Already covered by `API.md`; **no new endpoint** |
| POST | `/public/ngos/{org_id}/questions` | Anonymous, published profile only | Answer supported questions from currently approved public snapshot | No, P1 |

No additional API for AnomalyLab, fine-tuning, model weights, generic prompts, private RAG, conversation history or unrestricted document embeddings is approved at this stage.

## 4. ProofExtract: request and response

### POST `/api/v1/organizations/{org_id}/documents/{document_id}/versions/{version_id}/extractions`

**Input:** Path identifiers and optional `requested_fields` array limited to the supported invoice field allowlist. The uploaded file must already exist through the existing P0 document API. Do not accept arbitrary remote URLs, filesystem paths or unrestricted free-text prompts.

**Preconditions:** Authenticated active user with relevant `NGO_FINANCE` permissions; org/document/version composite ownership; file scanner and supported content checks; configured page/size budget. For review-only users the first implementation should deny triggering extraction until product approval grants that operation.

**Successful response:** HTTP 200 for bounded synchronous extraction, `data` containing:

| Field | Format | Meaning |
|---|---|---|
| `document_version_id` | UUID | Exact immutable source |
| `extractor_version` | String | Engine/parser version |
| `status` | Enum | `suggested`, `needs_manual_review`, `unsupported_document` |
| `fields` | Array | Typed field suggestions |
| `fields[].name` | Enum | `invoice_reference`, `invoice_date`, `amount`, optional `description` |
| `fields[].value` | String or null | Candidate typed value, not a committed ledger fact |
| `fields[].page_number` | Positive integer | 1-indexed page |
| `fields[].method` | Enum | `native_text`, `ocr` |
| `fields[].confidence` | Number or null | Only when extractor provides a meaningful confidence signal |
| `fields[].warnings` | Array of safe strings | Ambiguity and validation failures |
| `committed` | Boolean | Always `false` |
| `limitations` | Array | Non-verification and human-review caveats |

**Validation:** Amount is a decimal string, date ISO calendar format, field names allowlisted, page within source document bounds, no HTML/script markup rendered unsafely, no unsupported status escalation. Zero values are not a substitute for missing extraction.

**Financial commit:** User reviews or corrects suggestions and then explicitly invokes the ordinary authorized expenditure API. The AI endpoint has **no write access to `expenditures`**. The existing `evidence-links` API associates original document version after the user confirms. The document's authenticity remains unassessed unless a separate established process supports another status.

**Errors:**

| Status | Code | Reason |
|---|---|---|
| 401 | `AUTH_REQUIRED` | Session missing/expired |
| 403/404 | `ACCESS_DENIED` / `RESOURCE_NOT_FOUND` | Scope or resource not accessible; conceal private existence as appropriate |
| 413 | `FILE_TOO_LARGE` | Processing/upload policy exceeded |
| 415 | `INVALID_FILE_TYPE` | Unsupported content |
| 422 | `VALIDATION_ERROR` | Invalid identifiers/options or corrupt supported file |
| 429 | `RATE_LIMIT_EXCEEDED` | Processing quota exhausted |
| 503 | `DEPENDENCY_UNAVAILABLE` | OCR/model temporarily unavailable |

**Fallback:** Manual data entry, existing document viewer. No partial ledger changes. If extraction is too slow for synchronous HTTP, require approval for an async operation/job persistence contract and migration **before** implementing polling; do not return HTTP 202 without a durable job status resource.

## 5. ExplainMyAlert: existing finding contract

Use existing `GET /api/v1/organizations/{org_id}/findings/{finding_id}` from `API.md`. Render or extend its safe response to include:

- `finding_id`, `rule_code`, `rule_version`, `summary` / `explanation`.
- Observed, expected and difference amounts as decimal strings when relevant.
- Typed input record references that the caller is authorized to access.
- Exact rule inputs, source version metadata, reporting period, and limitations.
- Explicit neutral disclaimer: a finding is a review candidate, not a determination of misconduct.

The application/service must check tenant and reviewer assignment scope for the finding **and every linked record**. It must not query raw records using untrusted arbitrary reference IDs. Templates are versioned and tested against the deterministic `GrantTrace` result. No separate LLM endpoint is necessary.

## 6. AskJANVISHWAS: request and response

### POST `/api/v1/public/ngos/{org_id}/questions`

**Input:** JSON containing `question` (plain text, max length configured), optional `reporting_period` (validated period identifier) and no private document IDs. Authentication is not required, but rate limiting and abuse controls are mandatory.

**Authorization/read scope:**

1. Resolve current published snapshot through the same restricted public read model as the public NGO profile API.
2. Retrieve only approved facts, labels and public source references from that immutable snapshot.
3. Never accept user-provided snapshot IDs as permission to access withdrawn/unpublished versions.
4. Recheck publication state before release; retracted/superseded information is not a valid current answer.

**Response `data`:**

| Field | Type | Meaning |
|---|---|---|
| `status` | Enum | `answered`, `insufficient_evidence`, `unsupported_question` |
| `answer` | String | Neutral answer or abstention message |
| `organization_id` | UUID | Public organization |
| `snapshot_version` | Positive integer | Current published version |
| `reporting_period` | Object or null | Period used in answer |
| `published_at` | ISO timestamp | Publication context |
| `sources` | Array | Public snapshot item ID, approved source name/status/date and allowed URL |
| `limitations` | Array | Missingness, self-reporting and evidence caveats |

**Requirements:** Every numeric answer must exactly match approved snapshot facts and report the correct reporting period/currency. A source must resolve to a current approved fact supporting the statement. If insufficient evidence exists, return an honest abstention (HTTP 200 with `insufficient_evidence` for a valid question, not a fabricated value). A question requesting private documents, official fraud certification or legal determinations returns `unsupported_question` or a safe refusal. No independent database retrieval by an LLM.

**Errors:** 400/422 for invalid inputs, 404 for unpublished/retracted organization, 429 when rate limited, 503 when a required optional provider is unavailable. Prefer a deterministic structured-data fallback for supported intents; otherwise abstain.

## 7. Authorization, abuse, and privacy

- **Public:** Only current approved snapshot; apply public rate limits, input lengths, server-side cost caps and abuse detection. The public Q&A endpoint must not route requests into private retrieval paths.
- **Private OCR:** Enforce session, CSRF (if cookie auth), role, tenant, document version and record visibility checks before reading source bytes.
- **Private case explanations:** Reviewer assignments and NGO permissions from `API.md` apply to each finding and linked record.
- Do not log raw private document text, full AI prompts, credentials or sensitive extracted values. Use request ID, operation type, versions, duration, token count and safe error category.
- Reject attempts to inject tool commands through OCR text or question text. Model outputs cannot invoke direct database/storage changes.
- Never cache answers between organizations or authorization scopes; invalidate public cache on publication/retraction. No private output cache in first iteration.

## 8. Validation, timeouts and operational behavior

| Operation | Budget behavior | Failure behavior |
|---|---|---|
| Extraction | Server-enforced file/page/pixel/CPU/time limit | Return safe failure and manual entry path; no ledger write |
| Finding explanation | Existing read API budget | If source missing, state evidence unavailable; don't fabricate |
| Public question | Character/token, request-rate, inference-time and cost caps | Return deterministic result or abstention; no stale private fallback |

No automatic retry for expensive, non-idempotent external inference without bounded policy. Response creation must not silently upgrade `NGO_SUBMITTED` to independently verified. If a new route is added, extend the OpenAPI specification, versioned contracts and API tests.

## 9. External services, secrets and webhooks

- MVP: no AI provider and no AI webhook.
- P1 may use a local OCR binary/library; optional hosted model requires approved provider and lawful data processing.
- Server-only configuration proposals: `AI_FEATURES_ENABLED`, `OCR_ENGINE`, `OCR_MAX_PAGES`, `OCR_TIMEOUT_SECONDS`, `AI_PROVIDER`, `AI_PROVIDER_API_KEY` (only when approved), `AI_MAX_REQUEST_TOKENS`, `AI_MAX_COST_BUDGET`, `AI_REQUEST_TIMEOUT_SECONDS`. Final names must align with `API.md` and `ARCHITECTURE.md`.
- Never expose model API keys client-side. No generic public model endpoint. No unsigned webhook callbacks.

## 10. API contract acceptance tests

1. NGO A cannot extract NGO B's private document, including guessed UUIDs.
2. Revoked finance membership immediately blocks further extraction.
3. Unsupported/corrupt/oversized document yields safe error without expense mutation.
4. Extraction suggestions retain page/version source and require explicit human approval.
5. Explanation values, rule IDs and permitted links exactly match finding fixture.
6. Unassigned reviewer cannot read finding detail or evidence.
7. Public Q&A never references unpublished, superseded or retracted facts.
8. Missing funding stays unavailable rather than zero; contradictory reporting periods cause abstention.
9. Malicious document/question text cannot request privileged tools or force credential/source disclosure.
10. Rate-limit, provider timeout, parser error and safe fallback behaviors match the contract.

## 11. Approval blockers & Implementation Status (Updated 2026-11-29)

- **Implemented P1 Backend Contracts (Production-Gated):**
  - ProofExtract (`§4`), ExplainMyAlert (`§5`, migration `0012`), and **AskJANVISHWAS (`§6`)** (`POST /api/v1/public/ngos/{organization_id}/questions`, `POST /api/v1/public/questions`, `DELETE /api/v1/public/conversations/{conversation_id}`; `87` documented OpenAPI paths).
  - AskJANVISHWAS operates in deterministic/hybrid published-snapshot mode with `ASKJANVISHWAS_LLM_ENABLED=False` and `ASKJANVISHWAS_ALLOW_IN_PRODUCTION=False` (`503 GOVERNANCE_APPROVAL_REQUIRED` in production).
- **Remaining Governance Blockers Before Live Pilot / External LLM:** `D-17` (real NGO data consent), `D-18` (ProofExtract human-review workflow), `D-19` (external/hosted LLM DPA), and `D-20` (AskJANVISHWAS public Q&A rollout & taxonomy sign-off).


## 12. Phase 15.7 Centralized AI Governance & Full Integration Status (2026-12-02)

- All AI entry points (`proofextract`, `explainmyalert`, `askjanvishwas`) now enforce centralized fail-closed capability evaluation (`trustsetu.modules.ai_governance.policy.assert_capability_allowed`) and bounded-cardinality operational telemetry (`ai_governance/telemetry.py`).
- `PLATFORM_ADMIN` exposes `/api/v1/admin/ai-ops/{overview, models/{id}/verify, models/{id}/rollback, metrics}` backed by PostgreSQL migrations `0013_model_registry.py` (`96` documented OpenAPI paths), enforcing `D-17`–`D-22` pending `503 GOVERNANCE_APPROVAL_REQUIRED` blockers for `real_ngo_private` and `APP_ENV="production"`.
- Verified cleanly end-to-end (`235/235` backend pytest incl. `test_phase15_7_full_integration.py` `7/7`, `test_ai_governance.py` `7/7`, `10/10` `verify_api_live.py`, and live Edge CDP `5/5` journeys). See `../PHASE_15_7_COMPLETION_REPORT.md` and `../AI_CAPABILITY_MATRIX.md`.
