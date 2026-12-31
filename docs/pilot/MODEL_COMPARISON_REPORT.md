# TrustSetu360 × JANVISHWAS — Model Comparison Report (Step 09)

**Date:** 2026-12-30  
**Monitoring UI:** `/admin/ai-ops` (verified live in `docs/evidence/step08/screenshots/j08_admin_ai_ops.png`).

| Registered Model | Version | Framework | Integrity | Lifecycle | Prod Eligible | Primary Measured Metric |
|---|---|---|---|---|---|---|
| `anomalylab_iforest` | `15.5.0` | `scikit-learn==1.9.1` | `8/8` Verified | `STAGING_APPROVED` | **`NO-GO`** | `exp_15_7_002`: IF `F1=0.362`, `Legit FPR=0.333`; Evidence-Aware IF `F1=0.197`, **`Legit FPR=0.042`** |
| `askjanvishwas_hybrid` | `15.4.0` / `15.7.0` | `fastembed + onnxruntime==1.32.0` | `2/2` Verified | `STAGING_APPROVED` | **`NO-GO`** | EN `R@1=0.996`, HI `R@1=1.000`, MR `R@1=1.000`; Step 09 probes **`8/8`** |
| `explainmyalert_grounded` | `15.3.0` | Deterministic templates | N/A | `STAGING_APPROVED` | **`NO-GO`** | Zero-hallucination template grounding (`RULE-01`–`RULE-06`) |
| `proofextract_ocr` | `15.2.0` / `15.7.0` | `rapidocr_onnxruntime==1.2.3` | `3/3` Verified | `STAGING_APPROVED` | **`NO-GO`** | Synthetic `Exp B CER=0.0000`, `Exp C CER=0.0991`, `Amt EM=1.00` |
| `ollama_local` *(optional)* | — | Loopback OpenAI-compat adapter | Probe Ready | Disabled | **`NO-GO`** | Host probe: `UNAVAILABLE` (not installed) |

## Monitoring Dashboard Features Verified Live (`/admin/ai-ops`)

- Safety posture (`AI_PROVIDER=disabled`, `auto_retrain=false`, `auto_promote=false`).
- Pending Governance Decisions (`D-17`–`D-22`).
- Fail-closed AI Capability Policy Matrix.
- Registered Models with live `Verify SHA-256` button (verified `200 OK`, keeps content visible during refresh) & staging `Rollback`.
- Live AnomalyLab `exp_15_5_001` & **`exp_15_7_002` Step 07 Benchmark Comparison table**.
- Live process telemetry (`PROOFEXTRACT: Samples: 1 · p50: 6521.64 ms · p95: 6521.64 ms`).
