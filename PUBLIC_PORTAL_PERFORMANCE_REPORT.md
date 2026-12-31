# PUBLIC PORTAL PERFORMANCE REPORT — JANVISHWAS (Phase 13)

**Date:** 2026-11-27 · **Target Budget:** `< 500 ms` p95 for public discovery & detail read endpoints (`TEST_PLAN.md §13`)

---

## 1. Database Indexing & Query Design (`0010_phase13_janvishwas_public_portal.py`)

To ensure citizen queries scan only active `published` snapshots without touching draft/superseded/retracted rows:
- `public_snapshots_pub_published_at_idx`: Partial B-tree index on `(published_at DESC, public_name ASC, organization_id ASC) WHERE status = 'published'` supporting default `recent` pagination and tie-breaking.
- `public_snapshots_pub_geo_sector_idx`: Partial expression B-tree index on `(lower(public_state), lower(public_district), lower(public_sector)) WHERE status = 'published'`.
- `public_snapshots_pub_name_trgm_idx`: Partial GIN trigram index using `pg_trgm` (`public_name gin_trgm_ops WHERE status = 'published'`) accelerating substring `ILIKE` searches.
- `public_snapshot_items_snapshot_created_idx`: Composite B-tree index on `(snapshot_id, created_at ASC, id ASC)` for single-query ordered profile item fetches (zero N+1 queries).

---

## 2. Measured Uncached Benchmark Results

Executed `test_phase13_performance_100_published_and_mixed_workload_with_explain` (`services/api/tests/integration/test_phase13_janvishwas.py`) against live PostgreSQL 16 + FastAPI ASGI (`reset_public_snapshot_cache()` called prior to every sample iteration across `15` measured iterations over `100` published + `50` draft/retracted mixed snapshots):

| Workload | Cache State | Measured Latency | PRD Target (`< 500ms`) | Status |
|---|---|---|---|---|
| `GET /api/v1/public/ngos?page=1..3&page_size=20` | Uncached (`reset` each run) | **p50 `17.3 ms`**, **p95 `23.7 ms`** | `< 500 ms` | **PASS (~21× headroom)** |
| `GET /api/v1/public/ngos?search=Bench&state=Maharashtra&sector=Water` | Uncached (`reset` each run) | **p95 `26.5 ms`** | `< 500 ms` | **PASS (~18.9× headroom)** |
| `GET /api/v1/public/ngos/{organization_id}` | Uncached (`reset` each run) | **p95 `25.3 ms`** | `< 500 ms` | **PASS (~19.8× headroom)** |
| PostgreSQL `EXPLAIN` filtered & sorted plan | Live PostgreSQL planner | Verified plan emitted >= 1 rows cleanly | Non-empty plan | **PASS** |

## 3. Caching & Browser Concurrency Notes

- **Server-Side Cache (`PublicSnapshotCache`):** Caches projected public responses for `30s` and invalidates synchronously upon moderator `approve` (publish/supersede) or `retract` commit.
- **Browser Cache Revalidation:** Public endpoints return `ETag` + `Cache-Control: public, max-age=0, must-revalidate`, avoiding multi-second stale display in browser HTTP caches while retaining sub-30ms origin validation even on cold cache misses.
- **Frontend Production Bundle (`vite build`):** Transformed `808` modules in `12.33s` (`dist/assets/index-Dr7dRDtC.js` `281.54 kB` gzip; `dist/assets/index-VyhJhNsD.css` `6.96 kB` gzip). Lazy route code-splitting remains a clean post-MVP bundle optimization opportunity.
