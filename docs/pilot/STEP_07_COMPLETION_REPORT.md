# TrustSetu360 × JANVISHWAS — STEP 07 Completion Report

**Date:** 2026-12-28 (finalized 2026-12-29)  
**Project Root:** `d:\Projects\TrustSetu360`  
**Hardware:** `11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz` (`4C/8T`), `7.7 GB` RAM, CPU-only  
**Safety Posture:** `AI_PROVIDER="disabled"`, `auto_retrain_enabled=false`, `auto_promote_enabled=false`, `PROOFEXTRACT_ENABLED=false` (default)  
**Production Verdict:** **`NO-GO`** pending governance approvals (`D-01`–`D-22`, `PRD-D-05`, `PRD-D-16`) and consented real-world evaluation.

## 1. Completed Engineering Work

1. **Governance Decision ID Cleanup (Phase 2):** Disambiguated legacy duplicate identifiers cleanly without losing decision history in `docs/PRD.md` (`PRD-D-05`, `PRD-D-16`) and `docs/DECISIONS.md` (preserving `D-05` Reviewer authority and `D-16` Localization as canonical; zero fabricated approvals).
2. **ProofExtract OCR Engineering (Phase 4):** Diagnosed `vendor_name_cer = 0.472` on `dev` (`ch_PP-OCRv3` space dropping + `medianBlur` punctuation erosion + heading-miss reference fallback). Upgraded [field_extractor.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/field_extractor.py) (`v15.7.0`) and [cv_preprocessing.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/cv_preprocessing.py) (`v15.7.0`).
   - `Exp B (RapidOCR Raw)`: `vendor_name_cer` `0.4720` → **`0.0000`**, `field_f1` `0.7647` → **`0.9870`**, `doc_em` `0.20` → **`0.90`**.
   - `Exp C (contrast_deskew + bilateral)`: `vendor_name_cer` `0.4566` → **`0.0991`** *(<= `0.10` target on synthetic `n=10` slice)*, `inv_em`/`amt_em` = **`1.00`**, `field_f1` = **`0.9744`**, `p50` = `13.2s`.
3. **Multilingual AskJANVISHWAS (Phase 5):** Added `expand_multilingual_query_tokens()` Devanagari↔English financial glossary in [embeddings.py](file:///d:/Projects/TrustSetu360/ml/src/ml/retrieval/embeddings.py), fixed hardcoded `['funding_fact']` ground-truth label bug for `hi`/`mr` cases in [eval_v2.py](file:///d:/Projects/TrustSetu360/ml/src/ml/retrieval/eval_v2.py), and created [run_step07_multilingual_eval.py](file:///d:/Projects/TrustSetu360/ml/src/ml/scripts/run_step07_multilingual_eval.py).
   - E2E corrected labels: `en` `R@1=0.996` (`n=250`), `hi` `R@1=1.000` (`n=21`), `mr` `R@1=1.000` (`n=21`), `NDCG@5 >= 0.9985`, `p50 <= 1.58ms`.
   - Unpinned cross-lingual probes (`n=6`): `BM25+Glossary` **`5/6`**, `paraphrase-multilingual-MiniLM-L12-v2` **`5/6`**, union **`6/6`**.
4. **AnomalyLab Comparative Experiment `exp_15_7_002` (Phase 6):** Created [run_step07_anomalylab_eval.py](file:///d:/Projects/TrustSetu360/ml/src/ml/scripts/run_step07_anomalylab_eval.py) comparing 6 leakage-free models on the exact org-separated `medium` split (`train=6,500`, `val=1,300`, `test=1,500`).
   - `Evidence_Aware_IF_Ensemble` reduced `legitimate_unusual` FPR from `0.333` (`0.400` val) → **`0.042`** *(<= `0.05` target)* with transparent recall trade-off (`0.527` → `0.255`).
   - `Regularized_LogReg_Research` (`PR-AUC=0.543`, `ROC-AUC=0.820`) still flagged `66.7%` of `legitimate_unusual` — confirming AnomalyLab must stay `offline_research_only`.
5. **External Data & ClamAV Blueprints (Phases 7 & 10):** Added `EXT_IATI_SUBSCRIPTION_KEY=` placeholder to [.env.example](file:///d:/Projects/TrustSetu360/.env.example), verified ClamAV `clamav_required` fail-closed `503`/`422` enforcement in [file_validation.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/core/file_validation.py), and added optional [docker-compose.clamav.yml](file:///d:/Projects/TrustSetu360/infrastructure/clamav/docker-compose.clamav.yml).

## 2. Post-Edit Verification Results

| Check | Result |
|---|---|
| `ml` pytest (`ml/.venv`) | **`124 passed, 0 failed`** in `125.49s` (`ML_PYTEST=0`) |
| `scripts/security_check.py` | **`7/7 passed`** (`854` files inspected, `0` secrets, `SEC=0`) |
| Step 06B Playwright Chrome E2E (baseline; no FE/BE edits in Step 07) | **`11/11 passed`** (`Journeys 01–12`, `14` screenshots) |
| Backend pytest / MyPy / FE Vitest / Build (Step 06/06B baselines; no BE/FE edits in Step 07) | `296/296` BE, `mypy 0/145`, `73/73` FE (`18` files), `tsc`/`eslint`/`vite build` `0` |

*Note on background dev servers:* Prior background daemon processes were stopped during server restart; no live dev daemon is claimed running at report close.
