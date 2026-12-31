# PRE-PILOT BLOCKERS — TrustSetu360 × JANVISHWAS

**Date:** 2026-11-27 · **Assessment Context:** Separation between **Controlled Synthetic-Data Release (`GO`)** and **Real Government / Public Pilot Launch (`NO-GO`)**

---

## Why Real Pilot / Public Launch Is Strictly `NO-GO` Today

Engineering verification on synthetic data passes Gate 8, but **real user, NGO, financial, or citizen-portal deployment MUST NOT occur** until all technical hardening and formal governance approvals below are closed.

---

## 1. Mandatory Technical & Security Pre-Pilot Blockers

| # | Blocker | Current State | Required Pre-Pilot Action | Decision Ref |
|---|---|---|---|---|
| **B-01** | **Malware scanning disabled** | `MALWARE_SCAN_POLICY=disabled` (`not_scanned`) | Deploy ClamAV daemon, switch `MALWARE_SCAN_POLICY=clamav_required`, verify fail-closed EICAR rejection | `D-09` |
| **B-02** | **Frontend runtime dependency CVEs** | `npm audit` reports prod `zod` (`high`) and `react-router-dom` (`moderate`) advisories (plus 6 dev-only advisories) | Upgrade `zod` and `react-router-dom` in scoped security PR and re-run Vitest + CDP E2E | `AGENTS.md §5` |
| **B-03** | **Automated security & container scans unrun locally** | `semgrep`, `gitleaks`, `pip-audit`, `trivy`, and external pentest not executed locally (`NOT_RUN`) | Execute full SAST, secret-history, Python/container CVE scans in Linux CI + commission external penetration test | `SECURITY.md` |
| **B-04** | **Production secrets, TLS & ingress configuration** | `.env.example` / `docker-compose.yml` use dev credentials; `http://localhost` non-TLS; `TRUST_PROXY_HEADERS=False` | Provision KMS/vault secrets (`>=32`-char signing keys, unique DB/S3 creds), HTTPS/TLS termination, trusted proxy headers, encrypted off-host backups | `D-08`, `D-13`, `D-22` |
| **B-05** | **Server-side session revocation & password reset transport** | Stateless signed cookies (`8h` TTL) lack per-token revocation store; reset flow stores DB token without email provider/IP rate limit | Approve & implement session revocation/IdP choice (`D-03`) and transactional email + abuse limits before external users onboard | `D-03`, `D-15` |
| **B-06** | **Production-mode load & concurrency validation** | Tested single-worker `APP_ENV=development` (`echo=True`) only (`k6` not run) | Re-benchmark under `APP_ENV=production` multi-worker ASGI (`echo=False`) + reverse-proxy/shared rate limiters (`< 500ms` p95 across all private routes) | `D-14`, `D-15`, `D-22` |
| **B-07** | **Manual assistive accessibility & contrast audit** | Automated DOM/landmark/overflow (`320–1440px`) + Skip link passed; NVDA/VoiceOver + Lighthouse/Axe contrast scoring pending | Run WCAG 2.2 AA Axe/Lighthouse & screen-reader sign-off across authenticated & public workspaces | `T-14.6`, `D-16` |
| **B-08** | **Government API onboarding, SMTP/DLT & `D-16` sign-off** | Live govt portals fail-closed (`NO_PUBLIC_API` / `ACCESS_PENDING` / `GOVERNMENT_APPROVAL_REQUIRED`); `synthetic_gov_sandbox` blocked in prod; Email `local_capture` & SMS `blocked_disabled` | Complete official EntityLocker/API Setu/PFMS institutional onboarding, STQC/GIGW 3.0 audit, CERT-In 2022 log retention provisioning, DLT SMS/SMTP setup, and PO approval of `D-16` | `D-16`, `INTEGRATION_ARCHITECTURE.md` |

---

## 2. Unresolved Governance & Legal Decisions Blocking Pilot (`docs/DECISIONS.md`)

All `Pending` decisions required by `docs/DECISIONS.md §5` (`D-01`–`D-15`, `D-17`, `D-22`) require named Product Owner / Legal / Operations sign-off before real pilot authorization:
- **`D-01`, `D-02`:** Formal approval of modular monolith FastAPI + React + PostgreSQL architecture (`ARCHITECTURE.md`).
- **`D-03`, `D-04`, `D-05`:** Final auth/session/IdP policy, NGO onboarding authority, and Reviewer legal assignment authority.
- **`D-06`, `D-07`, `D-12`, `D-17`:** Publication Moderator governance authority, legal approval of public allowlisted disclosure fields & disclaimer copy, data retention/takedown policy, and lawful real NGO pilot data authorization.
- **`D-08`, `D-09`, `D-13`, `D-14`, `D-15`, `D-22`:** Cloud/on-prem hosting, private object storage KMS/retention, ClamAV policy, daily backup policy, verified RPO/RTO targets, and production rate-limit thresholds.
- **`D-10`, `D-11`:** Formal Product Owner sign-off on posted correction semantics and INR single-currency policy.
