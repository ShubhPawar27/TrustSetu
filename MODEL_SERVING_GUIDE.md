# MODEL_SERVING_GUIDE.md — TrustSetu360 × JANVISHWAS

**Module:** [`ml/src/ml/mlops/serving.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/serving.py)

## 1. Controlled Serving Guarantees

`ControlledModelServer.serve()` enforces:
1. **Payload Size Guard:** Rejects payloads exceeding `max_payload_bytes` (default `1,048,576` bytes).
2. **Fail-Closed Production Mode:** When `research_only=False` and `AI_PROVIDER="disabled"`, immediately routes to `fallback_fn` (`status="fallback"`, `fallback_reason="AI_PROVIDER=disabled"`).
3. **Revocation & State Check:** `REVOKED` and `RETIRED` models raise `ServingRejectedError`.
4. **Schema Compatibility:** `expected_feature_schema_version` must match the registered model's `feature_schema_version`.
5. **Checksum Verification:** `verify_model_integrity()` runs before model execution.
6. **Circuit Breaker & Timeout:** Consecutive failures >= `circuit_breaker_failure_threshold` (5) open the breaker for `circuit_breaker_cooldown_seconds` (60s), routing safely to deterministic fallback.
