# TrustSetu360 × JANVISHWAS — AI/ML Inference Performance Report (Step 12)

**Date:** 2026-12-30  
**Runtime:** CPU-only (`Intel i5-1135G7`, `7.75 GB` total RAM, no CUDA; `AI_PROVIDER=disabled`)  
**Fresh Evidence:** `scripts/verify-models.ps1` (`all_ok: true`, `4/4 PASS`)

| Capability | Artifact / Version | Checksums | Fresh Smoke Latency | Output / Safety Status |
|---|---|---|---:|---|
| **AnomalyLab** (`exp_15_5_001`) | `model_version=15.5.0`, `16` features | `8/8` | **`41.06 ms`** | `sample_decision_score=0.1436`; `production_deployment_allowed=false`; `step07_comparison_present=true` (`25.5%` recall @ `legit_fpr=0.042` offline research only) |
| **AskJANVISHWAS** (Hybrid EN/HI/MR) | ONNX + lexical/glossary | `2/2` ONNX | EN **`71.92 ms`** · HI **`1.15 ms`** · MR **`0.91 ms`** | All 3 languages `answered`; HI & MR glossary expansion active |
| **ExplainMyAlert** + Ollama probe | Template engine `15.3.0` | Verified | `< 5 ms` (probe) | `ollama_available=false` (`unavailable`, expected — `AI_PROVIDER=disabled`) |
| **ProofExtract** (`native_pdf` + RapidOCR fallback) | `rapidocr 1.2.3` | `3/3` models | **`1250.04 ms`** | `status=suggested`, `invoice_number=INV-S08-001`, `total_amount=24500.00 INR` (human review required; `PROOFEXTRACT_ENABLED=false` prod default) |

## Notes

- All AI/ML modules operate deterministically/locally without external LLM API calls or paid tokens.
- Production AI promotion remains **`NO-GO`** pending `D-17`–`D-21` and consented real NGO evaluation datasets.
