# Execution checkpoint, 5 December 2026

Production acceptance FAIL. Preserve the existing development database. This checkpoint supersedes historical test counts for this run only.

## Implemented
* Ingestion service and World Bank connector stage public observations, preserve upstream World Bank fields, use content-derived sync keys and reject operational commitment of real-world public-source batches. Historical rows have not been corrected.
* UniversalIngestionPanel, API types, phase17 frontend test and admin sync feedback now use preview_rows. Removed prefilled fictional expenditure. API.md records the contract.
* Declared the missing defusedxml dependency used by the existing parser. Added backend regression test test_public_sync_staging.py.

## Evidence
See docs/evidence/acceptance-dec05 for live API paths, frontend route declarations, read-only PostgreSQL counts, model hashes, test output and npm audit. Database revision 0019, 125 live API paths. Historical committed batch totals: World Bank 350, IATI 500, UN SDG 196 of 200 rows. These are import bookkeeping counts. Eligibility, authenticity of each row and correctness of historical operational records remain unverified. PostgreSQL and MinIO development containers reported healthy. Production build succeeded. Runtime npm audit reported two high and one moderate vulnerability. A partial test log is not a pass.

## Remaining work in priority order
1. Trace historical operational records and published disclosures to source batches, establish reversible corrections with finance and publication owners, and validate all ingestion paths including manual provenance. Source review, field mapping, scheduling and correction UI remain incomplete.
2. Run fresh migrations and synthetic seed in isolated PostgreSQL and MinIO, with explicit endpoints for every test. Never run the integration suite with its default development DSN. Verify restricted-role RLS, financial golden workflow and human-controlled publication/retraction.
3. Complete browser evidence by role, real OCR and retrieval evaluations, capability authorization, and scanner remediation. Measure performance under isolated load. Verify production-style staging, rollback and backup restoration.
4. Complete source-specific rights review and the feature working matrix. Governance decisions D-17 through D-22 remain pending. No public release.

Additional verification: the targeted public-sync test passed. The first backend unit run passed 164 tests and failed the exact table-inventory assertion because its expected set omitted the revision 0019 external_financial_adjustments table. The test now explicitly requires that table. Final suite output is in api-unit-final.txt. The isolated PostgreSQL container could not rebind loopback port 55435 on restart. The Edge screenshot launch was rejected by execution policy. Use isolated dynamic loopback ports on resumption. Frontend and ML results must be taken from completed suite summaries.
