# TrustSetu360 × JANVISHWAS — Role & Permission Matrix (Step 11)

**Date:** 2026-12-30 | **Status:** **`VERIFIED`** (`verify_tenant_isolation.py` **`8/8 PASS`**, `S11_TI=0`)

| Role | Scope | Financial Read/Write | Evidence Download | Disclosures | Review Cases | Admin / AI Ops |
|---|---|---|---|---|---|---|
| `NGO_ADMIN` | Own Org | Read / Write | Own Org | Draft / Submit | Read & respond clarifications | Denied (`403`/`404`) |
| `NGO_FINANCE` | Own Org | Read / Write | Own Org | Read | Respond clarifications | Denied (`403`/`404`) |
| `REVIEWER` | Assigned Org/Grant/Project | Read scoped only (`grant_a1=200`, `grant_a2=403`) | Scoped only | Read public | Review / decide assigned cases | Denied |
| `PUBLICATION_MODERATOR` | Platform | Denied (`404`) | Denied (`404`) | Approve / Return / Retract | Denied | Denied |
| `PLATFORM_ADMIN` | Platform | Denied (`404`) | Denied (`404`) | Read status | Assign scoped reviewer | Users, Onboarding, AI Ops, Integrations |
| Public Visitor | Public | Published snapshots only | Denied | Published `real_world` only | Denied | Denied |

- **Separation of Duties:** NGO users cannot self-approve disclosures; `PLATFORM_ADMIN` & `PUBLICATION_MODERATOR` cannot read private NGO financial ledgers or download private evidence.
- **Cross-Org Denial Verified:** `Org A -> Org B = 404`, `Org B -> Org A = 404`, `disabled user = 401`, `expired session = 404/401`, `internal reviewer notes redacted = True`.
