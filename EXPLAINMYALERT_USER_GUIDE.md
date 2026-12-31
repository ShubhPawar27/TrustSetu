# ExplainMyAlert User Guide — Phase 15.3

## What ExplainMyAlert Shows

Whenever GrantTrace surfaces a deterministic reconciliation candidate (`RULE-01` through `RULE-05`), NGO Finance users, NGO Admins, and Scoped Reviewers can inspect the **ExplainMyAlert — Evidence-Grounded Explanation** panel directly inside **Finding Detail** and **Reviewer Case Detail**.

> **Advisory Notice:** Every explanation carries the disclaimer: *"This explanation describes a rule-generated review candidate. It does not establish fraud, misconduct or regulatory non-compliance."*

---

## NGO & Reviewer Workflows

1. **Inspect Finding Breakdown (`FindingDetailPage`):**
   - View the **Finding Summary & Trigger Reason** alongside exact `observed`, `expected`, and `difference` INR figures.
   - Inspect **Authoritative Financial Calculation** formula and snapshot operands.
   - Click any `[REF-xx]` link inside **Validated Citations & Supporting Records** to navigate to the underlying expenditure, budget allocation, grant, or document provenance record.
   - Check the **Historical Context Warning** if ledger records changed after the reconciliation run (`is_stale = true`).
   - Switch display language (**English**, **Hindi**, **Marathi**) or record a **New Version Snapshot**.
2. **Institutional Reviewer Clarification Assistance (`CaseDetailPage`):**
   - Scroll to **Suggested Human Review & Clarification Questions**.
   - Click **Review & Edit** next to an advisory question to adjust its wording.
   - Click **Use in Clarification Form** to pre-populate the official clarification request modal.
   - You must still review and explicitly click **Send Clarification Request**—ExplainMyAlert never contacts NGOs, resolves cases, or escalates findings automatically.
