# Security & Compliance Verification — TrustSetu360 × JANVISHWAS

## 1. Access Control, Multi-Tenancy & PostgreSQL RLS

- Every protected API route performs server-side identity + membership/reviewer-scope checks (`authorize_org_financial_read`, `authorize_org_financial_write`, `require_platform_role`).
- Cross-tenant and unassigned-organization private endpoints fail closed with `403 ACCESS_DENIED` or `404 RESOURCE_NOT_FOUND` (existence concealment).
- PostgreSQL Row-Level Security (RLS) is enabled across tenant tables and extended in migration `0018` (`grant_installments`, `organization_registrations`, `organization_addresses`, `ingestion_batches`, `raw_ingestion_records`) alongside explicit `trustsetu_app` grants.

## 2. Public Portal vs Private & Synthetic Isolation

- `GET /api/v1/public/ngos`, `/facets`, `/analytics`, and `/public/ngos/{organization_id}` query exclusively `public_snapshots` where `status = 'published' AND environment_scope = 'real_world'`.
- In `approve_and_publish_snapshot()`, `APP_ENV == 'production'` explicitly rejects any `environment_scope == 'synthetic_demo'` snapshot (`409 STATE_CONFLICT`).
- Private evidence binaries (`storage_key` in MinIO) are never exposed in API payloads or public snapshots; downloads stream exclusively via authorized per-request checks with `X-Document-SHA256`.

## 3. Input Validation, Parsing & Network Hardening

- Ingestion parsers reject `<!ENTITY` XML XXE payloads, limit streams (`64 MB` XML/stream, `50,000` XLSX cells), strip reserved columns (`id`, `created_by`, `platform_roles`, `password_hash`, `environment_scope`), and neutralize CSV formula prefixes (`=`, `+`, `-`, `@`) on error exports.
- External source connectors (`connectors.py`) enforce an HTTPS host allowlist (`ALLOWED_PUBLIC_SOURCE_HOSTS`) including on HTTP `301`/`302` redirect hops; non-allowlisted or link-local/metadata IPs (`169.254.169.254`) raise `ValueError` immediately.
- CAPTCHA-gated (`data.gov.in`, `mcacdm.nic.in`) and login/MOU-gated government portals (`pfms.nic.in`, `fcraonline.nic.in`, `ngodarpan.gov.in`, `eanudaan.dosje.gov.in`) are never scraped or bypassed.
