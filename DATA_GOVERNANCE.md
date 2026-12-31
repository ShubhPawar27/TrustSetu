# DATA_GOVERNANCE.md — TrustSetu360 AI/ML Data Governance Policy

**Version:** `15.1.0` · **Status:** Enforced in `ml/` · **Real-Data Access:** **BLOCKED (`D-17`–`D-21` Pending)**

---

## 1. Governance Classification

| Data Tier | Status in Phase 15.1 | Controls |
|---|---|---|
| **Tier 0 — Synthetic Fixtures (`ml/datasets/`)** | **APPROVED (R&D & CI only)** | Enforced `is_synthetic=True`; fictional IDs (`SYNTH/...`); PDF `"SYNTHETIC TEST DOCUMENT"` watermarks; manifest restrictions attached. |
| **Tier 1 — Published Public Snapshots (`JANVISHWAS`)** | **SYNTHETIC EQUIVALENT ONLY** | Live public DB export not connected; synthetic `PublicCorpusBuilder` enforces `status='published'` + `PUBLIC_FIELD_ALLOWLIST`. |
| **Tier 2 — Real NGO Financial Records (`organizations`, `expenditures`)** | **BLOCKED (`D-17`, `D-21`)** | Zero DB export scripts, zero production DB connection strings in `ml/`. |
| **Tier 3 — Private Uploaded Documents (`document_versions`, MinIO)** | **BLOCKED (`D-17`, `D-18`, `D-19`)** | Zero MinIO access in `ml/`; no document text transmitted to external model providers. |

---

## 2. Mandatory Prohibitions

1. **No Real PII / Gov IDs:** Synthetic generators use hardcoded fictional pools (`ml/src/ml/generators/base.py`). Registration IDs use `SYNTH/` prefixes.
2. **No Fraud or Trustworthiness Target Labels:** AnomalyLab evaluation sets use `ordinary`, `injected_anomaly`, `legitimate_unusual`, and `unknown` labels only. Review decisions (`resolved`, `escalated`, etc.) must **never** be repurposed as fraud ground truth.
3. **No Ledger Writes from AI:** `ml/` operates offline in an isolated environment; only `services/api/` human-confirmed endpoints may create posted financial rows.
4. **No Public Exposure of Private/Retracted Data:** `PublicCorpusBuilder` excludes `retracted`/`superseded` snapshots and private keys (`storage_key`, `internal_notes`, `reviewer_notes`, `private_doc_ref`).
5. **No Untrusted Deserialization / Pickle Serving:** All datasets and manifests serialize as JSON/Parquet with SHA-256 checksums (`ml/registry/manifest_registry.py`).

---

## 3. Real-Data Unblock Prerequisites (`D-17`–`D-21`)

Before any real or pilot NGO records may enter preprocessing or evaluation:
- **`D-17`:** Legal/privacy authorization and data-retention schedule for NGO submissions.
- **`D-18`:** Approved OCR engine, license, page/CPU caps, and security sandbox.
- **`D-19`:** External/self-hosted LLM data-processing agreement (zero retention) and cost ceiling.
- **`D-20`:** AskJANVISHWAS source-citation & mandatory abstention sign-off.
- **`D-21`:** De-identification audit, representativeness check, and reviewer evaluation protocol for AnomalyLab.
