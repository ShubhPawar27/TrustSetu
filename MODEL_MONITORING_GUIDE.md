# MODEL_MONITORING_GUIDE.md — TrustSetu360 × JANVISHWAS

**Modules:** [`monitoring.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/monitoring.py), [`degradation.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/degradation.py), [`alerts.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/alerts.py)  
**Infra:** [`prometheus.mlops.yml`](file:///d:/Projects/TrustSetu360/infrastructure/monitoring/prometheus.mlops.yml), [`grafana_mlops_dashboard.json`](file:///d:/Projects/TrustSetu360/infrastructure/monitoring/grafana_mlops_dashboard.json)

## 1. Bounded-Cardinality Prometheus Metrics

- `trustsetu_ai_requests_total{capability, model_version, status}`
- `trustsetu_ai_fallbacks_total{capability, model_version, reason}`
- `trustsetu_ai_inference_latency_ms{capability, model_version}`
- `trustsetu_ai_drift_psi{capability, model_version}`
- `trustsetu_ai_checksum_failures_total{capability}`

**Privacy Guarantee:** Labels are strictly bounded; `org_id`, `user_id`, `document_id`, financial amounts, and query text are never emitted.

## 2. Alerting & Degradation

- `AlertManager` deduplicates alerts per `(capability, severity, alert_type)` within a cooldown window and redacts sensitive keys.
- `auto_retrain_enabled` and `auto_promote_enabled` are hardcoded `False`.
