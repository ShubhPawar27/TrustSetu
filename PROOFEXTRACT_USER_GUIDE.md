# ProofExtract User Guide — Phase 15.2 (NGO Finance Workflow)

## Overview

ProofExtract helps NGO Finance Officers and NGO Admins extract invoice numbers, dates, vendor names, and INR totals from uploaded PDF or image receipts without manual retyping—while keeping humans strictly in control of every accounting record.

> **Important Safeguard:** ProofExtract **never** posts an expenditure automatically and **never** publishes private documents or suggestions to JANVISHWAS.

---

## Step-by-Step Workflow (`DocumentDetailPage`)

1. **Upload or Open a Private Document:**
   Navigate to **Documents -> [Document Detail]** in your NGO workspace. If ProofExtract is disabled by governance policy, a clear banner explains that automated extraction is off and manual expenditure entry remains available.
2. **Run Suggestion Extraction (When Enabled in Approved Non-Production / Pilot Mode):**
   Choose a preprocessing profile (`contrast_deskew` default, or `binarize_clean` for noisy/compressed scans) and click **Run ProofExtract**.
3. **Inspect Suggestions & Warnings:**
   Each extracted field displays:
   - Normalized suggested value (ISO date `YYYY-MM-DD`, INR Decimal string e.g. `45000.00`).
   - Source method (`native_pdf` vs `rapidocr_onnxruntime`), page number, and raw confidence badge.
   - Arithmetic validation summary and abstention warnings (for example, ambiguous `DD/MM` vs `MM/DD` dates or non-INR totals).
4. **Verify, Correct, or Reject Each Field:**
   - **Accept** accurate fields, **Edit/Correct** OCR spacing/typos (your edit preserves the original AI suggestion in audit history), or **Reject / Mark Unavailable** if a field is unreadable.
   - Click **Confirm Reviewed Fields** (or **Reject Extraction** if unsuitable).
5. **Create an Unposted Draft Expenditure:**
   Once confirmed, select the target Grant, Project, Category, Invoice Date, and INR Amount, then click **Create Draft Expenditure**. TrustSetu360 saves a `status='draft'` expenditure and links the immutable document version as evidence so your team can review and formally post it in **Expenditures**.
