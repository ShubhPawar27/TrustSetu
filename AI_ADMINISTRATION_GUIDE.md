# AI_ADMINISTRATION_GUIDE.md — Operating AI Governance, Checksums & Rollbacks (`/admin/ai-ops`)

**Audience:** `PLATFORM_ADMIN` Operators & MLOps Engineers · **Route:** `/admin/ai-ops` · **API Prefix:** `/api/v1/admin/ai-ops`

---

## 1. Access Scope & Separation of Duties

- Only users holding active `PLATFORM_ADMIN` role can access `/admin/ai-ops` and `/api/v1/admin/ai-ops/*`.
- `NGO_ADMIN`, `NGO_FINANCE`, `REVIEWER`, `PUBLICATION_MODERATOR`, and `ANONYMOUS` receive `401`/`403`.
- **Ledger Isolation:** Platform/AI administrators viewing `/admin/ai-ops` see **zero** NGO invoices, expenditures, grant ledgers, donor details, or MinIO object `storage_key`s.

---

## 2. Daily Operational Tasks

1. **Inspect Safety Posture & Governance Gates:**
   - Open `/admin/ai-ops` -> confirm `Production AI: NO-GO`, `AI_PROVIDER: disabled`, `Auto Retrain / Auto Promote: false / false`, and `Pending Governance Decisions (D-17 to D-22)`.
   - Review the **AI Capability Policy Matrix** showing live state (`DISABLED`, `ENABLED`, `DETERMINISTIC_ONLY`, `BLOCKED_GOVERNANCE`, `OFFLINE_RESEARCH_ONLY`) and artifact integrity flags for all `10` capabilities.
2. **Verify Model Artifact Checksums (SHA-256):**
   - Click `Verify SHA-256` on any row in **Registered Models & Pipeline Artifacts** (or call `POST /api/v1/admin/ai-ops/models/{model_id}/verify` with `{"version": "..."}`).
   - Integrity pass displays `PASSED (SHA-256 verified)` and records an audit event (`mlops.model_integrity_verified`) in PostgreSQL `audit_events`. A checksum mismatch increments `trustsetu_ai_checksum_failures_total`.
3. **Execute Staging / Research Model Rollback:**
   - Click `Rollback` on an active/staging version, enter the target verified version and a written rationale, and confirm (`Execute Rollback`).
   - Backend executes `SELECT ... FOR UPDATE`, verifies target is neither `REVOKED` nor `RETIRED`, verifies `feature_schema_version` compatibility and target SHA-256 checksums, transitions versions transactionally in `ml_model_versions`, appends immutable rows to `ml_model_events`, and clears cached AskJANVISHWAS indices when rolling back `askjanvishwas*`.
   - **Note:** Rolling back to `PRODUCTION_APPROVED` or `ACTIVE` is automatically blocked (`503 GOVERNANCE_APPROVAL_REQUIRED`) while `D-17`–`D-22` remain pending.
4. **Inspect Operational Telemetry:**
   - Review per-capability counts (`requests`, `fallbacks`, `abstentions`, `validation failures`, `checksum failures`) and latency quantiles (`p50`, `p95`, `max` ms) in the UI or via `GET /api/v1/admin/ai-ops/metrics`.
