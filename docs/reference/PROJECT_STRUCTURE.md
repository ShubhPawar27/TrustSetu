# Project Repository Structure — TrustSetu360 × JANVISHWAS

**Pattern:** Python FastAPI modular monolith + React/TypeScript + worker + PostgreSQL + private object storage. Only one organization domain and one public JANVISHWAS read model.

```text
trustsetu360/
├── README.md
├── .env.example
├── .gitignore
├── docker-compose.yml
├── pyproject.toml                     # optional shared Python tooling
├── Makefile
├── .github/workflows/ci.yml
├── docs/
│   ├── feature.md
│   ├── MASTER_PROJECT_BLUEPRINT.md
│   ├── ROLE_WORKFLOWS.md
│   ├── PROJECT_STRUCTURE.md
│   ├── DATA_MODEL_AND_APIS.md
│   ├── AI_ML_DESIGN.md
│   ├── SECURITY_AND_GOVERNANCE.md
│   ├── IMPLEMENTATION_ROADMAP.md
│   ├── ADRs/
│   └── diagrams/
├── apps/
│   └── web/
│       ├── package.json
│       ├── vite.config.ts
│       ├── src/
│       │   ├── app/                      # routes, providers and layouts
│       │   ├── pages/
│       │   │   ├── public/
│       │   │   │   ├── NgoDirectory.tsx
│       │   │   │   ├── NgoTransparency.tsx
│       │   │   │   └── PublicProjects.tsx
│       │   │   ├── ngo/
│       │   │   │   ├── Overview.tsx
│       │   │   │   ├── Profile.tsx
│       │   │   │   ├── Grants.tsx
│       │   │   │   ├── ImportLedger.tsx
│       │   │   │   ├── Evidence.tsx
│       │   │   │   ├── Projects.tsx
│       │   │   │   ├── Clarifications.tsx
│       │   │   │   └── Disclosures.tsx
│       │   │   ├── reviewer/
│       │   │   │   ├── CaseQueue.tsx
│       │   │   │   ├── CaseDetail.tsx
│       │   │   │   └── ReviewerReports.tsx
│       │   │   ├── donor/
│       │   │   │   └── SharedGrants.tsx
│       │   │   └── admin/
│       │   │       ├── RoleAssignments.tsx
│       │   │       ├── SourceObservations.tsx
│       │   │       └── JobsAudit.tsx
│       │   ├── features/
│       │   │   ├── auth/
│       │   │   ├── organizations/
│       │   │   ├── grants/
│       │   │   ├── expenses/
│       │   │   ├── evidence/
│       │   │   ├── reviews/
│       │   │   ├── projects/
│       │   │   ├── janvishwas/           # public transparency and source views
│       │   │   ├── disclosures/
│       │   │   └── assistant/
│       │   ├── components/               # evidence badge, source citation, statuses
│       │   ├── lib/api.ts
│       │   ├── lib/permissions.ts
│       │   ├── hooks/
│       │   ├── i18n/
│       │   └── styles/
│       └── tests/
├── services/
│   └── api/
│       ├── pyproject.toml
│       ├── alembic.ini
│       ├── alembic/versions/
│       ├── src/trustsetu/
│       │   ├── main.py
│       │   ├── core/
│       │   │   ├── config.py
│       │   │   ├── security.py
│       │   │   ├── permissions.py
│       │   │   ├── database.py
│       │   │   ├── object_storage.py
│       │   │   └── audit.py
│       │   ├── modules/
│       │   │   ├── auth/
│       │   │   ├── organizations/
│       │   │   ├── grants/
│       │   │   ├── accounting/
│       │   │   ├── projects/
│       │   │   ├── documents/
│       │   │   ├── reconciliation/
│       │   │   ├── review_cases/
│       │   │   ├── source_registry/
│       │   │   ├── janvishwas/           # publication/read model, no duplicate org model
│       │   │   ├── disclosures/
│       │   │   ├── ai_assistant/
│       │   │   ├── reporting/
│       │   │   └── notifications/
│       │   ├── rules/
│       │   │   ├── duplicate_invoice.py
│       │   │   ├── balance_mismatch.py
│       │   │   ├── out_of_period.py
│       │   │   └── missing_evidence.py
│       │   ├── jobs/
│       │   │   ├── import_expenses.py
│       │   │   ├── extract_documents.py
│       │   │   ├── publish_snapshot.py
│       │   │   └── export_report.py
│       │   └── integrations/           # interfaces only until authorized
│       └── tests/
│           ├── unit/
│           ├── integration/
│           ├── permission/
│           ├── api_contract/
│           └── golden_data/
├── packages/
│   ├── analytics/
│   │   ├── feature_builder.py
│   │   ├── robust_statistics.py
│   │   ├── isolation_forest_experiment.py
│   │   └── evaluation.py
│   ├── document_intelligence/
│   │   ├── text_extract.py
│   │   ├── ocr.py
│   │   ├── field_candidates.py
│   │   └── confidence_checks.py
│   └── shared_contracts/
├── datasets/
│   ├── synthetic/                    # all files labelled synthetic
│   │   ├── organizations.csv
│   │   ├── grants.csv
│   │   ├── expenses.csv
│   │   ├── publication_snapshots.json
│   │   └── README.md
│   └── schemas/
├── scripts/
│   ├── seed_demo.py
│   ├── verify_fixture_cases.py
│   └── restore_backup_check.sh
└── infrastructure/
    ├── docker/
    ├── db/
    └── monitoring/
```

### Module ownership rules
1. **Organizations** owns canonical NGO identity and its private workspace; `janvishwas` owns only published disclosure snapshots and public search/read logic.
2. **Accounting** owns source transaction records; `reconciliation` calculates exceptions and publishes findings; `review_cases` owns human decisions.
3. **Documents** owns object keys and evidence metadata; no domain package exposes raw object keys to the public client.
4. **Disclosure** performs approval, sanitization and snapshot versioning; never publish directly from draft financial tables.
5. **AI assistant** can call only approved domain retrieval interfaces with a user permission context; it cannot bypass authorization.
6. **Backend** remains the source of truth for permissions; React role navigation is usability only.

### Example `.env.example` keys (never commit real secrets)
```dotenv
APP_ENV=development
DATABASE_URL=postgresql+psycopg://trustsetu:change-me@db:5432/trustsetu
REDIS_URL=redis://redis:6379/0
OBJECTSTORE_ENDPOINT=http://minio:9000
OBJECTSTORE_BUCKET=private-evidence
OBJECTSTORE_ACCESS_KEY=local-only-placeholder
OBJECTSTORE_SECRET_KEY=local-only-placeholder
SESSION_SECRET=replace-for-local-development
AI_PROVIDER=disabled
AI_API_KEY=
```

### Definition of done for each feature
User story + permission matrix + backend schemas + migration + happy-path test + negative authorization test + audit event where applicable + UI states (loading/empty/error) + fixture demo + documentation update.
