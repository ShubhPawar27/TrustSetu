# Contributing to TrustSetu360 × JANVISHWAS

Read [AGENTS.md](./AGENTS.md) before modifying code.

## Key Engineering Rules
1. Never commit `.env`, API keys, passwords, private backups, or real NGO evidence.
2. Preserve `AI_PROVIDER=disabled`, `auto_retrain_enabled=false`, `auto_promote_enabled=false`, and `NYAYASETU` exclusion.
3. All monetary math must use exact `Decimal` (no floats); never mix currencies without traceable rates.
4. Keep `synthetic_demo` and `real_world` strictly isolated; run destructive tests only on disposable DBs.
5. Run checks before PR:
   - `.\scripts\run-tests.ps1 -Suite all`
   - `.\scripts\verify-models.ps1`
