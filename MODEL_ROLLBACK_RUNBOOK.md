# MODEL_ROLLBACK_RUNBOOK.md — TrustSetu360 × JANVISHWAS

**Module:** [`ml/src/ml/mlops/rollback.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/rollback.py)

## 1. When to Roll Back

- Artifact checksum mismatch or suspected tampering.
- Performance degradation below policy gate (`check_performance_degradation`).
- Critical data/score drift or elevated fallback/error rate.
- Any privacy/citation violation (`private_leak_rate > 0` or `citation_accuracy < 1.0`).

## 2. Execution Steps

1. Run via CLI:
   `python -m ml.scripts.mlops_cli rollback --model-id <id> --from-version <bad> --to-version <good> --actor-role RELEASE_APPROVER --reason "<reason>"`
2. `RollbackManager.rollback()` verifies:
   - Target version is not `REVOKED` or `RETIRED`.
   - Target `feature_schema_version` is compatible.
   - Target artifact SHA-256 checksums pass.
3. Transitions current version to `DEPRECATED` (or `REVOKED` if `revoke_current=True`) and restores target version if `DEPRECATED`.
4. If no prior model version is safe, route to deterministic fallback (`AI_PROVIDER=disabled` / GrantTrace / native PDF / keyword search).
