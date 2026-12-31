# DATA_QUALITY_REPORT.md — Automated Validation & Distribution Summary

**Version:** `15.1.0` · **Sources:** `ml/reports/quality_report_small.json`, `ml/reports/quality_report_large.json`, CLI `validate`

---

## 1. Automated Gate Results (`pipeline validate`)

| Check | `small` Profile | `large` Profile | Documents (`100`) |
|---|---|---|---|
| Required fields & Pydantic schema compliance | **PASS (`0` failures)** | **PASS (`0` failures)** | **PASS (`0` failures)** |
| Duplicate ID check | **PASS (`3,934` unique)** | **PASS (`108,064` unique)** | **PASS (`100` unique)** |
| Monetary precision (`INR`, `Decimal > 0`, 2 dp) | **PASS (`0` warnings)** | **PASS (`0` warnings)** | N/A |
| Referential integrity (`grant_id`, `org_id`) | **PASS (`0` orphans)** | **PASS (`0` orphans)** | N/A |
| Synthetic boundary (`is_synthetic=True`) | **PASS (`100%`)** | **PASS (`100%`)** | **PASS (`100%`)** |
| PDF SHA-256 & annotation parity | N/A | N/A | **PASS (`100/100`)** |

---

## 2. Financial Distributions Observed

| Metric | `small` Profile (`3,934` rows) | `large` Profile (`108,064` rows) |
|---|---|---|
| **Posted vs. Superseded** | `3,646` posted (`92.7%`), `288` superseded (`7.3%`) | `100,000` posted (`92.5%`), `8,064` superseded (`7.5%`) |
| **Missing `invoice_reference` rate** | `15.23%` (`0.1523`) | `14.88%` (`0.1488`) |
| **Amount Min / Median / Max (INR)** | `510.37` / `25,645.67` / `49,998.78` | `500.43` / `25,294.60` / `49,999.67` |
| **Category Counts** | `travel: 713`, `programme: 704`, `equipment: 658`, `other: 657`, `admin: 620`, `salaries: 582` | `equipment: 18,267`, `programme: 18,218`, `admin: 18,139`, `travel: 18,020`, `salaries: 17,763`, `other: 17,657` |

---

## 3. Document Preprocessing Quality (`preprocess-documents`)

- **Processed:** `100 / 100` OK (`0` errors, `0` corrupt magic-byte rejections on valid set).
- **Distribution:** `31` invoices, `27` grant agreements, `22` project reports, `20` payment vouchers.
- **Limitations:** Synthetic distributions use uniform category sampling and bounded synthetic INR ranges; they test pipeline mechanics and invariants, not empirical real-world NGO expenditure patterns.
