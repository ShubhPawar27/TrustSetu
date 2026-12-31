# TrustSetu360 × JANVISHWAS — Troubleshooting Guide

| Symptom | Cause | Resolution |
|---|---|---|
| `docker info` fails | Docker Desktop offline | Launch Docker Desktop and wait for Linux Engine healthy |
| `psycopg` Windows event loop error | Default `ProactorEventLoop` | Launch via `.\scripts\start-local.ps1` (`--loop trustsetu.main:selector_loop_factory`) |
| `503 DEPENDENCY_UNAVAILABLE` on upload | `MALWARE_SCAN_POLICY=clamav_required` with daemon offline | Start ClamAV sidecar (`>=4 GB` free RAM) or use `disabled` ONLY in non-prod dev |
| `403 Invalid or missing CSRF token` | Missing `X-CSRF-Token` header on cookie mutation | Read `X-CSRF-Token` from `/auth/login` or `/auth/me` response header |
| ProofExtract `not_scanned` blocked | `clamav_required` policy active | Screen document via ClamAV before OCR/AI inference |
| Low RAM warning when starting ClamAV | `clamd` needs `~1.5 GB` RAM | Keep ClamAV optional locally; run on staging host (`D-22`) |
