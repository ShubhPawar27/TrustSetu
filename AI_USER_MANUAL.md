# AI_USER_MANUAL.md — End-User Guide for AI-Assisted Features

**Audience:** NGO Admin / Finance, Institutional Reviewers, and Citizens on JANVISHWAS

---

## 1. For NGO Finance & Admin (`ProofExtract` & `ExplainMyAlert`)

### ProofExtract — Invoice & Receipt Suggestion Assistant (`DocumentDetailPage`)
- Upload a PDF, PNG, or JPEG evidence document cleanly via **Documents & Evidence**.
- If ProofExtract is enabled in your synthetic/staging workspace, click **Extract Fields** on a document version:
  - AI-suggested `invoice_number`, `invoice_date`, `vendor_name`, `total_amount`, and `currency` appear alongside **bounding-box coordinates (`bbox`)**, page numbers, and uncalibrated heuristic confidence scores.
  - Original model suggestions are **never** posted automatically to your ledger. You may **Accept**, **Correct**, **Reject**, or **Mark unavailable** per field, save edits, click **Confirm Suggestions**, and then optionally **Prefill Unposted Expenditure Draft** (`status='draft'`).
  - If ProofExtract is disabled or temporarily unavailable (`503`), enter expenditures manually under **Expenditures** or **CSV Imports** without interruption.

### ExplainMyAlert — Finding Explanations (`FindingDetailPage`)
- Click any GrantTrace reconciliation finding (`RULE-01`–`RULE-06`) to view deterministic INR operands (`observed_amount`, `expected_amount`, `difference_amount`), cited supporting records (`REF-*`), limitations, and plain-language summaries in **English (`en`)**, **Hindi (`hi`)**, or **Marathi (`mr`)**.
- Explanations remain **historical snapshots** linked to the original rule run (`stale` warnings appear if subsequent ledger edits occur, without overwriting past findings).
- Remember: a finding is a **review candidate**, never an accusation of fraud or misconduct.

---

## 2. For Institutional Reviewers (`CaseDetailPage`)

- Inside an assigned review case, the **ExplainMyAlert** panel displays the deterministic calculation breakdown and **Suggested Review Questions**.
- Clicking **Prefill Question** copies a candidate question into the **Request Clarification** box for you to **review, edit, and explicitly submit**. No clarification or case transition ever occurs automatically.

---

## 3. For Citizens (`AskJANVISHWAS` on `/ask` and `/ngos/:id`)

- Ask questions about **currently published** NGO funding, expenditures, projects, registrations, and FCRA declarations on `/ask` or inside any public NGO profile.
- Toggle **English**, **हिन्दी**, or **मराठी**. When choosing Hindi or Marathi, an explicit notice clarifies that English published snapshot text is the primary verified baseline and answers fall back cleanly to verified English figures (`INR`) when needed.
- Every numerical answer displays clickable **`[CIT-xx]`** source badges, reporting periods, and publication timestamps. Questions asking for private invoices, bank balances, unpublished drafts, or compliance scores are refused/abstained cleanly.
