# MODEL_PROMOTION_POLICY.md — TrustSetu360 × JANVISHWAS

**Modules:** [`evaluation_gates.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/evaluation_gates.py), [`promotion.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/promotion.py)  
**Policies:** `ml/configs/release_policies/{proofextract,explainmyalert,askjanvishwas,anomalylab}.json`

## 1. Technical & Governance Gates

Every promotion evaluates:
1. **Integrity:** All registered artifacts match SHA-256 checksums and are non-revoked.
2. **Model Card & Rollback Target:** Validated JSON/MD model card and explicit `rollback_target`.
3. **Capability Technical Thresholds:**
   - `proofextract`: `field_f1 >= 0.90`, `numeric_exact_match >= 1.0`, `latency_p95_ms <= 2000`.
   - `explainmyalert`: `citation_accuracy >= 1.0`, `numeric_consistency >= 1.0`, `unsupported_claim_rate <= 0.0`, `latency_p95_ms <= 500`.
   - `askjanvishwas`: `citation_precision >= 0.95`, `private_leak_rate <= 0.0`, `abstain_accuracy >= 0.90`, `latency_p95_ms <= 750`.
   - `anomalylab`: `pr_auc >= 0.70`, `recall_at_k >= 0.65`, `false_positive_rate <= 0.05`, `is_reproducible == True`, `latency_p95_ms <= 250` (`offline_research_only: true`).
4. **Governance Decisions:** `PRODUCTION_APPROVED` and `ACTIVE` are strictly denied (`PromotionDeniedError`) while `D-17`–`D-22` remain pending.
