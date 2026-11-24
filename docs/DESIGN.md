# DESIGN.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Status:** Draft design-system specification · **Date:** 23 November 2026

## 1. Product design principles

**Direction:** Institutional clarity with human accessibility. Build understandable, evidence-driven NGO operations and public transparency rather than a gamified scoring interface. Prioritize information before decoration, clear primary actions, neutral language, source provenance, consistent financial terms, and progressively disclosed detail. Never suggest government certification, legal compliance or NGO trustworthiness without authority.

## 2. Design tokens

| Token | Value | Purpose |
|---|---|---|
| `brand-primary` | `#16675B` | Primary actions, navigation accents |
| `brand-hover` | `#125548` | Hover |
| `brand-soft` | `#EAF3F0` | Subtle brand backgrounds |
| `text-primary` | `#1B2B34` | Main content |
| `text-secondary` | `#4D5D64` | Supporting text |
| `text-muted` | `#67767C` | Low-priority metadata |
| `surface-page` | `#F7F8F7` | Page background |
| `surface-card` | `#FFFFFF` | Content surfaces |
| `surface-subtle` | `#F0F3F2` | Secondary surface |
| `border-default` | `#D9E1DF` | Dividers/controls |
| `link` | `#125A91` | Text links |
| `focus` | `#1467A7` | Focus ring |
| `success` | `#19663C` | Successful completion |
| `warning` | `#815500` | Needs attention |
| `danger` | `#AA2C31` | Validation/error/destructive |
| `info` | `#145A87` | Informational |

Use paired pale backgrounds for semantic messaging and always preserve appropriate contrast. Do not express status by color alone. Light mode is the initial baseline; dark mode is out of MVP unless separately approved.

**Fonts:** Inter or approved system sans, with future Noto Sans Devanagari when localization is approved. Body: 15px/24px; H1: 28px/36px; H2: 24px/32px; H3: 20px/28px; H4: 16px/24px; display: 36px/44px. Use tabular numerals for accounting tables.

**Spacing:** 4px base; steps 4, 8, 12, 16, 20, 24, 32, 40, 48 and 64px. Default control 40px high; touch target at least 44px when possible. Border radius 4–12px; restrained shadows.

**Layout:** Maximum content width 1440px; 12-column desktop grid, 8-column tablet, 4-column mobile; 248px authenticated sidebar and 64px topbar as proposed defaults. Breakpoint bands: <480, 480–767, 768–1023, 1024–1439, ≥1440px. Prefer responsive stacking over horizontal scrolling, except wide financial tables where a deliberate scroll affordance is required.

## 3. Navigation and shells

**Public:** Home → Explore NGOs → NGO Profile with Overview, Funding, Expenditure, Projects, Transparency and Sources. Public header and footer must not imply official government endorsement.

**NGO:** Dashboard, Profile, Documents, Grants, Projects, Expenditures, Reconciliation, Clarifications, Disclosures, Team. Show actions according to actual backend permissions.

**Reviewer:** Dashboard, Assigned Cases, Case Detail, Evidence and History.

**Moderator/Admin:** Publication queue, disclosure review, scoped access administration. Platform administration does not imply private financial-read permission.

Authenticated shell must show active organization context clearly for multi-organization users. Navigation visibility improves usability but never substitutes for server authorization.

## 4. Shared component inventory

Reuse existing components for: primary/secondary/tertiary/destructive buttons; text, currency, email and date inputs; select/multiselect; form error text; cards; data tables; sort/filter controls; pagination; badges with text; confirmation dialog; banner/toast; breadcrumbs; loading skeleton; empty/error panel; document upload; version history; private evidence preview; source/reference metadata; case timeline; financial metric tile; financial chart plus accessible table.

### Buttons and forms

- One dominant primary action per local workflow; secondary for alternative actions; destructive always confirm.
- All forms have explicit labels and required markers, preserve inputs after validation failure, use inline errors and block duplicate submissions.
- Currency entry must make INR clear; use numeric strings for API payloads and localized rendering only for display.
- Validate date ranges and referenced organization/grant/project, but let the backend be the authority.
- Provide success states only after the server confirms persistence.

### Data tables

Include heading, financial unit and reporting period. Use right-aligned currency columns, descriptive status text, visible sort controls, pagination and authorized row actions. On small screens use stacked cards or accessible horizontal scrolling. Do not download private data from unapproved APIs.

### Charts

Use bars for award/receipt/expenditure comparisons, category breakdowns for reported spending and lines only when periods make longitudinal analysis meaningful. Suggested neutral series: teal `#16675B`, blue `#315F86`, bronze `#8B6A35`, purple `#72618D`, gray `#79878B`. Every chart needs a text alternative or table and source/reporting labels. Missing amounts are not zero; no fraud/trust score visualization.

## 5. Domain-specific screens

| ID | Screen | Required content/action |
|---|---|---|
| PUB-01/02 | Home and NGO search | Search name, filter state/district/sector, pagination, unpublished exclusion |
| PUB-03 | Public NGO profile | Approved identity, source/date/status, reporting period |
| PUB-04/05 | Funding/expenditure | Distinct award/receipts/spend values, chart/table and provenance |
| PUB-06/07 | Public projects/transparency | Approved summaries and neutral disclosure indicators |
| NGO-01/02 | Dashboard/profile | Organization context, editable profile, links to permitted tasks |
| NGO-03 | Documents | Secure upload, validation, version list and authorized retrieval |
| NGO-04/05 | Grants/detail | Awards, receipts, allocation and distinct remaining balances |
| NGO-06 | Projects | Project and allocation creation/revisions |
| NGO-07 | Expenditure ledger | Scoped filters, evidence, draft edits and historical corrections |
| NGO-08 | Import | Upload, preview, row errors, explicit commit and status |
| NGO-09 | Reconciliation | Trigger run, view rules and differences, inspect input records |
| NGO-10 | Clarifications | Questions, responses, evidence and immutable history |
| NGO-11/12 | Disclosure/team | Draft→submit states; membership permissions |
| REV-01/02 | Reviewer dashboard/queue | Only assigned cases, filters, status and recency |
| REV-03/04/05 | Case and evidence | Rule operands, source documents, clarification, decision reason, timeline |
| ADM-01/02 | Publication moderation | Public preview, source checks, approve/return/retract confirmation |
| ADM-03 | User administration | Authorized role changes and audit history |

## 6. Five-step CSV import experience

1. Upload CSV; show limits and privacy context.
2. Preview mapped columns and row count.
3. Validate; display row/field errors without committing.
4. Review valid import summary and confirm explicitly.
5. Commit once; show persistent batch ID, counts and outcome.

A failed upload or validation must never display fake success. Provide retry without duplicating committed transactions.

## 7. Reviewer case experience

The case header shows case status and authorization-scoped context. A calculation panel displays rule ID/version, observed amount, expected amount and difference. Evidence list links to private document versions. Timeline lists actor, action and timestamp. A request for clarification must require a message; a resolved/unsubstantiated/escalated decision requires rationale. NGO responses must not overwrite the reviewer history.

## 8. Public disclosure design

A disclosure draft shows only selected public-safe fields and approved source labels. A clear privacy preview separates what will appear publicly from internal data. The moderator sees submitted proposed information, not unfettered private ledgers. Publishing produces a new version. Retracting removes the active public view but preserves authorized history. Render source status accurately: NGO submitted, reviewed for consistency, external observation, not available, not assessed, not applicable. Do not inflate those to “government verified.”

## 9. Loading, empty and error states

- Loading: skeletons for lists; progress and disable-repeat controls for uploads/commits and publication.
- Empty: “No grants added yet”; “No review cases match your filters”; “No published funding information is available for this period.”
- Errors: field-specific errors, access denied, document unavailable, failed reconciliation, stale publication, safe retry.
- Missing source: state “Not available” or “Not assessed”; never silently show ₹0.
- Toasts: limited to actual confirmed results, never optimistic claims for financial commits.

## 10. Accessibility and writing style

Target WCAG 2.2 AA: semantic headings, keyboard access, 4.5:1 normal text contrast, 3:1 large text and essential UI indicators, visible focus, labels/error descriptions, accessible charts/tables and reduced-motion support. Motion 120–220ms maximum for ordinary transitions; avoid animation that obscures operational status. Use plain English, neutral findings, accurate money labels and sources. Dates should be human readable (e.g., 23 Nov 2026); money displays Indian digit groups (e.g., ₹12,00,000) and preserves decimal precision in data contracts.

## 11. Acceptance checklist

- [ ] Every P0 role uses consistent shells and navigation.
- [ ] Shared components, token colors and forms are reused.
- [ ] Money is labelled with units, period and exact financial meaning.
- [ ] Every public figure comes from an approved snapshot with source metadata.
- [ ] Every critical action has loading, success and failure handling.
- [ ] Private evidence downloads are authorized and visibly private.
- [ ] Case decisions show rationale and audit history.
- [ ] Keyboard, mobile and chart/table accessibility are tested.
- [ ] No NGO fraud/trust score or unsupported official seal appears.

**Status:** Draft. Product behavior remains governed by `PRD.md`; actual UI paths and component library must be reconciled with the repository.
