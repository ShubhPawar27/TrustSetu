# JANVISHWAS Public User Guide

**Portal Routes:** `/` (Home), `/ngos` (Directory), `/ngos/:organizationId` (NGO Transparency Profile)  
**Access:** Open read-only access — no account or sign-in required.

---

## 1. Discovering Published NGOs (`/`, `/ngos`)

1. Open `/` (**JANVISHWAS Home**) to search by NGO name, filter by State or Sector, view live portal totals (`Published NGOs available`, `States represented`, `Sectors covered`), or inspect recently published profiles.
2. Submitting the search form navigates to `/ngos` (**Explore Approved NGOs**) with URL-synced query parameters (`search`, `state`, `district`, `sector`, `sort`, `page`).
3. Only **Moderator-Approved & Published** disclosure snapshots appear in search and directory results. Drafts, returned submissions, historical superseded revisions, and retracted disclosures are excluded.

---

## 2. Reading an NGO Transparency Profile (`/ngos/:organizationId`)

Each published profile provides structured, non-evaluative civic context:
- **Publication & Period Context:** Displays `Published` date, `Snapshot vN` version indicator, and exact `Reporting period` (`YYYY-MM-DD to YYYY-MM-DD`).
- **Reported Funding & Recognized Expenditure:** Clearly separates sanctioned **Grant Awarded (Approved)** commitments from **Actual Funding Received** and **Recognized Expenditure** totals (`₹ INR`), alongside category breakdowns.
- **Charts & Accessible Data Tables:** Both the Funding Comparison bar chart and Expenditure Breakdown chart provide a `"View data table"` / `"Show bar chart"` toggle so every figure is readable via screen readers and keyboard navigation.
- **Missing vs. Zero Values:** Disclosed `₹0.00` values are displayed explicitly only when approved in the snapshot; undisclosed figures appear as **`Not available`** and are never fabricated as zero.
- **Registrations & FCRA Reference Information:** Shows only authorized, source-backed registration or FCRA disclosures, paired with the explicit statement that *"Absence of FCRA data does not imply non-compliance."*
- **Source References & Verification Labels:** Every disclosed item carries source attribution (`source_name`, `source_date`) and one of:
  - `NGO submitted` (self-reported by an authorized NGO administrator)
  - `Reviewed for consistency` (checked against uploaded supporting evidence during review)
  - `External source observed` (referenced from an authorized external observation)
  - `Not available` / `Not assessed` / `Not applicable`

---

## 3. Accessibility & Keyboard Support

- Press `Tab` on any page to reveal the **Skip to main content** link (`#main-content`), press `Enter` to jump directly past navigation.
- All filters, profile anchor links (`#section-funding` through `#section-sources`), chart data-table toggles, and pagination buttons support full keyboard navigation and responsive viewing down to `320px` mobile widths.
- **Disclaimer:** JANVISHWAS is a preview public disclosure interface and is **not** an official government certification or NGO fraud/trustworthiness score.
