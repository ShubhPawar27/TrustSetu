# TrustSetu360 × JANVISHWAS — AI Website Integration Report (Step 07)

**Date:** 2026-12-28

| UI Surface | Route | Connected API | Model / Engine | Honest Unavailable / Gate State | Evidence |
|---|---|---|---|---|---|
| **AskJANVISHWAS** | `/ask` | `POST /api/v1/public/questions` | SQL + BM25 + Devanagari glossary + optional ONNX (`AI_PROVIDER=disabled`) | Multilingual fallback banner; safe `"Outside Public Scope"` refusal | Playwright J10 + `askjanvishwas_step07` |
| **ProofExtract Panel** | `/dashboard/:orgId/documents/:id` | `POST .../extractions` | Native PDF / optional RapidOCR `v15.7.0` | Disabled by default (`PROOFEXTRACT_ENABLED=false`, `503`); human confirmation required | Playwright J05 + `proofextract_step07` |
| **ExplainMyAlert Panel** | `/dashboard/:orgId/reconciliations/:runId/findings/:id` | `POST .../explanation` | Deterministic `RULE-01`..`06` templates (`en`/`hi`/`mr`) | LLM enhancement explicitly disabled (`D-19`) | Playwright J07 + `EXPLAINMYALERT_EXPERIMENT_MANIFEST.json` |
| **CSV Validation Guide** | `/dashboard/:orgId/imports` | `POST .../inputs/explain-validation` | Deterministic remediation rules | Zero fabricated AI phrasing | Playwright J06 + `test_step06_full_integration.py` |
| **AI Operations Console** | `/admin/ai-ops` | `GET /api/v1/admin/ai-ops/overview`, `POST .../verify`, `POST .../rollback` | PostgreSQL model registry + live SHA-256 | Displays `Production AI: NO-GO`, `AI_PROVIDER: disabled`, `anomalylab_iforest` offline-only | Playwright J12 (`Verify SHA-256` HTTP `200`) |

Zero hardcoded predictions, dummy charts, or fabricated AI responses exist in production routes (`apps/web/src` static scan: `0` `TODO`/`FIXME`/empty handlers/`NYAYASETU`).
