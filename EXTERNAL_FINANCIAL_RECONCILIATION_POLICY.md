# EXTERNAL_FINANCIAL_RECONCILIATION_POLICY.md — TrustSetu360 × JANVISHWAS

1. **Authoritative Ledger Sovereignty:** `grants`, `funding_receipts`, `budget_allocations`, and `expenditures` remain strictly governed by authorized NGO financial entries and superseding correction workflows (`AGENTS.md §9`). Automated external syncs NEVER write or overwrite these tables.
2. **Exact INR Arithmetic:** All amounts use `Decimal` quantized to `0.01` (`NUMERIC(18,2)` in `external_source_observations`), never floating point.
3. **Deterministic Variance Classification (`matching/reconciler.py`):**
   - `matched`: Variance `== 0.00` against `grant.award_amount` (`grant_award`) or sum of `funding_receipts.amount` (`disbursement_observation`).
   - `amount_mismatch`: Non-zero variance computed (`observed - internal`) and persisted with explanatory note for human review.
   - `unrecorded_in_ledger`: External reference matches no authoritative NGO grant.
   - `needs_human_review` / `informational_only`: Profile conflicts or metadata notices.
4. **Human Accountability:** NGO financial officers and assigned Reviewers record explicit `human_review_status` (`acknowledged`, `disputed`, `reconciled`) + rationale via `/observations/{id}/review`.
