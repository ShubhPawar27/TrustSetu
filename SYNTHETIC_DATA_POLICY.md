# Synthetic Data Policy & Environment Isolation — TrustSetu360 × JANVISHWAS

**Policy Mandate:** Real-world data (`environment_scope = 'real_world'`) and synthetic demonstration data (`environment_scope = 'synthetic_demo'`) MUST NEVER mix in storage, queries, analytics, or public JANVISHWAS disclosures.

## 1. Two Strictly Separated Scopes

| Attribute | Real-World Environment (`real_world`) | Synthetic Demonstration Environment (`synthetic_demo`) |
|---|---|---|
| `environment_scope` column | `'real_world'` | `'synthetic_demo'` |
| `documents.is_synthetic_demo` | `false` | `true` |
| `data_origin` labels | `OFFICIAL_PUBLIC`, `AUTHORIZED_GOVERNMENT`, `INTERNATIONAL_PUBLIC`, `NGO_SUBMITTED`, `THIRD_PARTY_PUBLIC` | `SYNTHETIC_DEMO` |
| Seed / Load Mechanism | [`scripts/ingest_real_world_data.py`](file:///d:/Projects/TrustSetu360/scripts/ingest_real_world_data.py) & authenticated uploads | [`scripts/seed_synthetic_demo_env.py`](file:///d:/Projects/TrustSetu360/scripts/seed_synthetic_demo_env.py) (refuses `APP_ENV=production`) |
| Public JANVISHWAS Portal (`/api/v1/public/*`) | Only explicitly moderator-approved `published` snapshots with `environment_scope = 'real_world'` | **Strictly excluded** (`WHERE environment_scope = 'real_world'`; returns `404` on `/public/ngos/{id}`) |
| Production Moderation Guard | Permitted through normal human moderator workflow | **Blocked (`409 STATE_CONFLICT`)** in `approve_and_publish_snapshot()` when `APP_ENV == 'production'` |

## 2. Deterministic Synthetic Generator Bounds

- Uses deterministic RNG seed (`3602026`) and UUIDv5 keys so repeated runs are idempotent.
- Generates clearly marked `[SYNTHETIC DEMO]` names, `.invalid` synthetic contact domains, and `SIM/<STATE>/2026/...` registration numbers so zero synthetic row can ever be mistaken for a real registered Indian NGO.
- Used exclusively for feature demonstrations, reviewer workflow simulation, UI scale testing, and AnomalyLab offline ML benchmarking (`ml/`).
