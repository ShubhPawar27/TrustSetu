# Financial Reconciliation Rules (GrantTrace `RULE-01` – `RULE-10`) — TrustSetu360 × JANVISHWAS

All GrantTrace rules are **100% deterministic**, use exact `Decimal` arithmetic (`NUMERIC(18,2)`), produce reproducible SHA-256 `finding_fingerprint` values, and emit neutral verification language (never automated fraud or wrongdoing accusations).

| Rule Code | Name | Evaluation Logic | Output Fields |
|---|---|---|---|
| `RULE-01` | Duplicate Reference Detection | Detects multiple posted expenditures sharing identical `invoice_reference` or duplicate transaction patterns within a grant | `observed_amount`, `supporting_records` |
| `RULE-02` | Expenditure Exceeds Allocation / Ceiling | Compares category or total recognized spend against current `budget_allocations` / `award_amount` | `observed_amount`, `expected_amount`, `difference_amount` |
| `RULE-03` | Out-of-Period Expenditure | Flags posted expenditures whose `expense_date` falls outside grant/project start and end boundaries | `observed_amount`, `supporting_records` |
| `RULE-04` | Missing Supporting Evidence | Flags posted expenditures above `evidence_required_above_amount` (or required categories) with zero ready `EvidenceLink` rows (`storage_unavailable` skips cleanly without false flags) | `observed_amount`, `data_completeness` |
| `RULE-05` | Reported Balance Mismatch | Compares NGO-submitted `reported_balances` against deterministic `calculations.py` balances (`remaining_award`, `funds_received`, `recognized_expenditure`, etc.) | `observed_amount`, `expected_amount`, `difference_amount` |
| `RULE-06` | Unallocated Grant Expenditure | Detects posted expenditures in budget categories lacking an active `BudgetAllocation` | `observed_amount`, `supporting_records` |
| `RULE-07` | Unmatched or Excess Funding Receipt | Checks two conditions: (a) cumulative `funding_receipts` > `sanctioned_amount`/`award_amount`, and (b) duplicate receipt `reference_number` values within a grant | `severity="high"|"medium"`, `difference_amount` |
| `RULE-08` | Duplicate Supporting Document Reference | Detects a single `document_version_id` linked across multiple posted expenditures having distinct `invoice_reference`/`transaction_reference` keys without split confirmation | `severity="medium"`, `linked_expenditure_count` |
| `RULE-09` | Missing Utilization Certificate (UC) | Triggers only when `grant.status IN ('completed', 'closed')` (or `require_utilization_certificate=True`) with posted spend > 0 and no `utilization_certificate` linked | `severity="high"`, `data_completeness="partial"` |
| `RULE-10` | Unusual Expenditure Pattern Indicator | Requires `>= 8` posted transactions and non-zero population `pstdev`; flags entries strictly exceeding `mean + 3 * pstdev` as a neutral statistical review cue | `severity="low"`, `three_sigma_threshold` |
