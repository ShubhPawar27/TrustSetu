# MODEL_GOVERNANCE_POLICY.md — TrustSetu360 × JANVISHWAS

## 1. Role-Based Access Control (RBAC)

Defined in [`ml/src/ml/mlops/security.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/security.py):
- `ML_ENGINEER` / `DATA_SCIENTIST`: log experiments, register datasets, register `EXPERIMENTAL` models, run evaluations, check drift.
- `MODEL_VALIDATOR` / `REVIEWER_LEAD`: validate models (`REGISTERED -> VALIDATED`).
- `RELEASE_APPROVER` / `PLATFORM_GOVERNANCE`: approve staging/production, activate, deprecate, retire, revoke, rollback, restore backups.
- `NGO_ADMIN`, `NGO_FINANCE`, `PUBLIC_USER`: **zero** MLOps registry or promotion permissions.

## 2. Prohibited Uses & Human Authority

- **No NGO fraud/trustworthiness scores (`S-04`).**
- **No autonomous ledger mutation, review case creation, or disclosure publication.**
- **No automatic retraining or automatic promotion (`auto_retrain_enabled=false`, `auto_promote_enabled=false`).**
- Production rollout remains blocked while `D-17` through `D-22` are pending.
