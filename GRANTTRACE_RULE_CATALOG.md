# GRANTTRACE_RULE_CATALOG.md — TrustSetu360 × JANVISHWAS

**Module:** `services/api/src/trustsetu/modules/reconciliation/`  
**Ruleset Version:** `1.0.0` (`RULESET_VERSION = "1.0.0"`, Decision `D-P10-03`)  
**Engine Type:** 100% Deterministic (No LLMs, No ML models, No probabilistic thresholds)  
**Last Updated:** 2026-11-25

---

## 1. Core Principles & Invariants

1. **No Mutation of Financial History:** GrantTrace reads posted expenditures, funding receipts, current budget allocations (`is_current = TRUE`), evidence link metadata, and submitted reported balances under snapshot isolation. It never creates, edits, or deletes ledger entries.
2. **No Fraud or Misconduct Conclusions:** Every finding carries neutral, plain-language explanation and is explicitly surfaced as a **review candidate** requiring human reviewer adjudication.
3. **Exact Decimal Arithmetic:** All monetary computations reuse `modules/accounting/calculations.py` (`Decimal`, quantized to `0.01` INR, `NUMERIC(18,2)`). Floating-point arithmetic is strictly prohibited.
4. **Reproducible Fingerprinting:** Every run computes a deterministic SHA-256 `input_fingerprint` over canonicalized JSON (sorted keys, sorted lists, `str(Decimal)`, ISO-8601 dates, explicit `null`). Equivalent completed evaluations are reused (`HTTP 200`, `reused=true`).
5. **Distinction of Missing vs. Zero:** Absence of expenditures, allocations, evidence configurations, or reported balances is never coerced to `0.00`.

---

## 2. Deterministic Rule Catalog (`RULESET_VERSION = "1.0.0"`)

### `RULE-01` — Duplicate Invoice Reference (`v1.0.0`)
- **Implementation:** `rules/rule01_duplicate_invoice.py` (`Rule01DuplicateInvoice`)
- **Purpose:** Identify multiple `posted` expenditure records within the same grant that share an identical normalized invoice reference.
- **Normalization:** Trim leading/trailing whitespace, collapse internal whitespace runs to a single space, convert to uppercase (`"  inv-2026  pipe-01 "` → `"INV-2026 PIPE-01"`).
- **Exclusions & Guardrails:**
  - Blank or `null` `invoice_reference` values are skipped.
  - `draft`, `superseded`, and `void` expenditures are excluded so historical corrections and draft tests do not trigger false duplicates.
  - Legitimate same-invoice splits remain preserved in the ledger and are surfaced as review candidates, never blocked at entry.
- **Monetary Operands:** `observed_amount = None`, `expected_amount = None`, `difference_amount = None`.
- **Supporting Records (`finding_records`):** Each matching posted expenditure linked with `record_role = "subject"`.
- **Known Limitations:** Cannot detect visually identical scanned invoices with differing typed `invoice_reference` strings or OCR typos.

---

### `RULE-02` — Budget Category Overspend (`v1.0.0`)
- **Implementation:** `rules/rule02_budget_overspend.py` (`Rule02BudgetOverspend`)
- **Purpose:** Identify budget categories where total recognized (`posted`) expenditure exceeds the sum of active (`is_current = TRUE`) budget allocations for that category within the grant.
- **Formula:**
  $$\text{category\_spend} = \sum \text{posted expenditures in category}$$
  $$\text{category\_budget} = \sum \text{allocations where } \text{is\_current} = \text{TRUE}$$
  $$\text{Trigger if } \text{category\_spend} > \text{category\_budget} \implies \text{difference} = \text{category\_spend} - \text{category\_budget}$$
- **Exclusions & Guardrails:**
  - Categories with posted spend but **no current allocation** are skipped rather than treated as zero budget (policy: missing budget setup is distinct from overspend).
  - Archived budget revisions (`is_current = FALSE`) and superseded/draft/void expenditures are excluded.
- **Monetary Operands:**
  - `observed_amount`: Total posted spend in category (INR)
  - `expected_amount`: Current allocated budget for category (INR)
  - `difference_amount`: Overspend (`observed - expected`, INR)
- **Supporting Records (`finding_records`):** Current `budget_allocation_id`(s) as `"subject"`, contributing `expenditure_id`(s) as `"supporting"`.
- **Known Limitations:** Aggregates allocations across projects within the grant by category name; exact string match on category name.

---

### `RULE-03` — Out-of-Period Expenditure (`v1.0.0`)
- **Implementation:** `rules/rule03_out_of_period.py` (`Rule03OutOfPeriod`)
- **Purpose:** Identify `posted` expenditures whose `expense_date` falls outside the inclusive grant period or the linked project period.
- **Condition:**
  - Grant period check: `expense_date < period_start` or (`period_end` is set and `expense_date > period_end`)
  - Project period check: `expense_date < project.start_date` or (`project.end_date` is set and `expense_date > project.end_date`)
- **Exclusions & Guardrails:**
  - Boundary dates (`expense_date == start_date` or `expense_date == end_date`) are valid (inclusive).
  - Ongoing grants/projects (`end_date IS NULL`) only enforce the `start_date` lower bound.
  - Expenditures lacking `expense_date` are skipped.
- **Monetary Operands:** `observed_amount = None`, `expected_amount = None`, `difference_amount = None`.
- **Supporting Records (`finding_records`):** Out-of-period `expenditure_id` as `"subject"`.
- **Known Limitations:** Evaluates recorded `expense_date`; cannot determine whether an out-of-period expense represents an approved prior-period adjustment without reviewer context.

---

### `RULE-04` — Missing Required Evidence (`v1.0.0`)
- **Implementation:** `rules/rule04_missing_evidence.py` (`Rule04MissingEvidence`)
- **Purpose:** Identify `posted` expenditures matching an **explicitly configured** evidence requirement that lack an active supporting document link.
- **Configuration Policy:**
  - Only evaluates when `evidence_required_above_amount` (strictly `exp.amount > threshold`) or `required_evidence_categories` is explicitly configured on the run/settings.
  - When unconfigured, returns **zero findings** rather than inventing universal requirements.
- **State Distinction:**
  - `present`: ≥ 1 linked `DocumentVersion` with `processing_status IN ('ready', 'uploaded', 'scanning')` → **Pass (no finding)**.
  - `absent`: 0 evidence links → **Finding** (`"A supporting document required by this configuration is not found in the evidence records for transaction {ref}."`).
  - `quarantined`: Only linked to `quarantined` or `failed` document versions → **Finding** noting quarantine/unavailability, linking `document_version_id` as `"supporting"`.
  - `storage_unavailable`: Skips findings safely rather than failing open as missing evidence.
- **Monetary Operands:** `observed_amount = None`, `expected_amount = None`, `difference_amount = None`.
- **Known Limitations:** Checks existence and processing status of linked private evidence metadata; does not inspect file contents (OCR/extraction is deferred to P1 ProofExtract).

---

### `RULE-05` — Balance Mismatch (`v1.0.0`)
- **Implementation:** `rules/rule05_balance_mismatch.py` (`Rule05BalanceMismatch`)
- **Purpose:** Compare NGO-submitted balances in `reported_balances` against deterministically calculated grant metrics from `accounting/calculations.py`.
- **Supported `balance_type` Values:** `remaining_award`, `remaining_received_funds`, `recognized_expenditure`, `funds_received`, `undisbursed_award`.
- **Condition:** Exact Decimal equality (`reported_amount == calculated_amount`). Any discrepancy generates a finding (`difference = reported - calculated`).
- **Exclusions & Guardrails:**
  - If no `reported_balances` exist for the grant, `RULE-05` skips evaluation (never fabricates reported amounts).
  - If the calculated metric is `None` (e.g. `remaining_award` when zero posted expenditures exist), evaluation is skipped rather than coercing `None` to `0.00`.
- **Monetary Operands:**
  - `observed_amount`: Reported amount (INR)
  - `expected_amount`: System-calculated amount (INR)
  - `difference_amount`: `reported - calculated` (INR)
- **Known Limitations:** Compares against posted system records at snapshot time; external unrecorded bank fees or timing differences require human review.

---

### `RULE-06` — Invalid Transaction Values (`v1.0.0`, Ingestion-Enforced)
- **Implementation:** `rules/rule06_invalid_transactions.py` (`Rule06InvalidTransactions`) & Phase 8/9 ingestion validators (`modules/accounting/router.py`, `modules/accounting/csv_import.py`).
- **Purpose:** Enforce structural and domain validity (`amount > 0.00`, `NUMERIC(18,2)`, `currency == 'INR'`, valid ISO `YYYY-MM-DD`, same-org `grant_id`/`project_id`) before records enter `posted` status.
- **Decision (`D-P10-02`):** Enforced deterministically at ingestion time (API validation `422` and CSV row-level validation errors). Registered in `RuleRegistry` for complete `RULE-01`–`RULE-06` ruleset coverage; produces zero reconciliation-time findings by design.
