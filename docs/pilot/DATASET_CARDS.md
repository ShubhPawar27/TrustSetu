# TrustSetu360 × JANVISHWAS — Dataset Cards Summary (Step 07)

**Date:** 2026-12-28

| Dataset | Origin / License | Size / Splits | Checksums / Versioning | Permitted Use | Limitations |
|---|---|---|---|---|---|
| **`proofextract_v2`** | Synthetic generator (`is_synthetic=true`) | `500` docs (`dev=350`, `test=150`; native PDF, scanned PDF, JPEG, clean image, rotated, blurred, multipage) | `ml/datasets/proofextract_v2/annotations_v2.json` | Offline OCR extraction benchmarking | Synthetic English templates; no real scanned Indian NGO invoices or Devanagari scans |
| **`explain_my_alert_v2`** | Synthetic generator (`seed=153`) | `140` cases (`RULE-01`..`06`, `en`/`hi`/`mr`, abstention & injection) | `sha256: e8f9425f...` | Deterministic grounding & safety tests | Synthetic rule contexts only |
| **`askjanvishwas_v2`** | Synthetic canonical profiles (`is_synthetic=true`) | `24` snapshots, `262` chunks, `384` cases (`en`, `hi`, `mr`, refusal, retraction) | `sha256: 65a6eb6b...` | Retrieval, citation, retraction, multilingual tests | Small `hi`/`mr` sets (`n=21` each); fixed hardcoded `funding_fact` labels in Step 07 |
| **`anomalylab_medium`** | Synthetic ledger (`seed=2026`) | `9,300` posted (`train=6,500`, `val=1,300`, `test=1,500`, `93` orgs, org-separated) | `source_sha256: 1a83b754...` | Offline research benchmarking (`exp_15_5_001`, `exp_15_7_002`) | Synthetic anomalies only; real NGO spend patterns differ |
| **World Bank India Open Data** | CC BY 4.0 (`search.worldbank.org`) | `350` `source_records` in `trustsetu` | `observed_at: 2026-12-04` | International development context | USD commitments/projects — NOT Indian NGO grants or receipts |
| **IATI Open XML (`open.unicef.org`)** | IATI Publisher License | `500` `source_records`, `809` adjustments (`mapping_version=2.0.0`) | `observed_at: 2026-12-04` | International aid transparency | USD partner transactions — NOT domestic audited NGO ledgers |
