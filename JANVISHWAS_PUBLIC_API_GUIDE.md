# JANVISHWAS Public API Guide

**Base Prefix:** `/api/v1`  
**Authentication:** None (anonymous read-only public transparency API)  
**Source Authority:** Strictly derived from `public_snapshots` rows where `status = 'published'` and their immutable `public_snapshot_items`. Drafts, submitted disclosures, returned revisions, superseded history, retracted snapshots, private ledgers, documents, storage keys, and internal reviewer notes are strictly excluded.

---

## 1. Endpoints Overview

| Method | Path | Rate Limit (Provisional `D-15`) | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/public/ngos` | `60 req/min` per client IP | Paginated search, filter, and sort of currently published NGO profiles |
| `GET` | `/api/v1/public/ngos/facets` | `60 req/min` per client IP | Live counts (`published_ngos_count`) and distinct states, sectors, and districts |
| `GET` | `/api/v1/public/ngos/{organization_id}` | `120 req/min` per client IP | Full currently published NGO transparency profile (`404` otherwise) |

---

## 2. `GET /api/v1/public/ngos`

### Query Parameters

| Parameter | Type | Constraints / Behavior |
|---|---|---|
| `search` | `string` (optional) | Max 120 chars; whitespace collapsed; null bytes rejected (`422`); SQL wildcards (`%`, `_`, `\`) safely escaped for case-insensitive partial matching against `public_name` |
| `state` | `string` (optional) | Max 100 chars; case-insensitive exact match on `public_state` |
| `district` | `string` (optional) | Max 100 chars; case-insensitive exact match on `public_district` |
| `sector` | `string` (optional) | Max 100 chars; case-insensitive partial match on `public_sector` |
| `sort` | `string` (default `recent`) | Whitelist only: `recent` (`published_at DESC, public_name ASC, organization_id ASC`) or `name_asc` (`public_name ASC, published_at DESC, organization_id ASC`); other values return `422 VALIDATION_ERROR` |
| `page` | `integer` (default `1`) | Bounded `1..1000` (`>1000` returns `422`) |
| `page_size` | `integer` (default `20`) | Bounded `1..100` |

### Response Shape

```json
{
  "data": [
    {
      "organization_id": "11111111-1111-1111-1111-111111111111",
      "public_name": "Community Water Access Initiative",
      "public_state": "Maharashtra",
      "public_district": "Amravati",
      "public_sector": "Rural Water & Sanitation",
      "public_description": "...",
      "published_at": "2026-11-24T13:25:43+00:00",
      "reporting_period_start": "2026-04-01",
      "reporting_period_end": "2027-03-31"
    }
  ],
  "meta": {
    "page": 1,
    "page_size": 20,
    "total": 1,
    "total_pages": 1,
    "filters_applied": { "state": "Maharashtra" },
    "sort": "recent"
  },
  "request_id": "..."
}
```

---

## 3. `GET /api/v1/public/ngos/facets`

Returns `published_ngos_count` and sorted distinct values for `states`, `sectors`, and `districts_by_state` computed solely from `public_snapshots WHERE status = 'published'`.

---

## 4. `GET /api/v1/public/ngos/{organization_id}`

Returns the current published snapshot projection (`organization`, `publication`, `reporting_period`, `funding`, `expenditure`, `projects`, `registrations`, `transparency_indicators`, `sources`):
- Financial values (`amount_value`) are formatted as exact `INR` decimal strings (`NUMERIC(18,2)` parity) and never fabricated as zero when missing.
- Each disclosed item carries `source_name`, `source_status` (`NGO_SUBMITTED`, `REVIEWED_FOR_CONSISTENCY`, `EXTERNAL_SOURCE_OBSERVED`, `NOT_AVAILABLE`, `NOT_ASSESSED`, `NOT_APPLICABLE`), and `source_date`.
- `transparency_indicators` includes neutral availability flags and explicit non-accusatory FCRA status (`"Absence of FCRA data does not imply non-compliance"` when unassessed).
- Returns `404 RESOURCE_NOT_FOUND` (with `Cache-Control: private, no-store, max-age=0`) for unknown IDs as well as `draft`, `submitted`, `returned`, `superseded`, or `retracted` snapshots.

---

## 5. HTTP Caching, Rate Limiting & Headers

- **Caching & Revalidation:** Public responses return `ETag` and `Cache-Control: public, max-age=0, must-revalidate` backed by server-side `PublicSnapshotCache` (`30s` TTL, synchronously invalidated on `approve` and `retract` commits) so moderator retractions take effect immediately across both API clients and web browsers.
- **Rate Limits:** Exceeding `60/min` (search/facets) or `120/min` (detail) returns `429 RATE_LIMITED` with an explicit integer `Retry-After` header. Client IP ignores `X-Forwarded-For` unless `TRUST_PROXY_HEADERS=True`.
- **Security Headers:** All public responses emit `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and (while pre-launch) `X-Robots-Tag: noindex, nofollow`.
