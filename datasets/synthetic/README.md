# Synthetic Datasets — TrustSetu360 × JANVISHWAS

> **CRITICAL NOTICE:** ALL DATA IN THIS DIRECTORY IS FICTIONAL AND SYNTHETIC.  
> IT DOES NOT REPRESENT REAL NGOS, INDIVIDUALS, TRANSACTIONS, OR GOVERNMENT RECORDS.  
> Synthetic data is allowed only in explicitly identified development and testing environments.  
> Auto-seeding in production environments is strictly prohibited.

---

## Included Datasets

### 1. `organizations.csv`
Fictional NGO master records for testing multi-tenant isolation, onboarding, and public transparency.
- **NGO 1 (Primary Golden Fixture):** "Community Water Access Initiative" (Rural water security project)
- **NGO 2 (Isolation Test):** "Pratham Shiksha Foundation" (Primary education initiative)

### 2. `grants.csv`
Fictional grant awards with explicit dates, award amounts, and funding sources.
- Award: ₹12,00,000.00 (INR) to Community Water Access Initiative

### 3. `receipts.csv`
Fictional tranche receipts against grants.
- Tranche 1: ₹6,00,000.00
- Tranche 2: ₹4,00,000.00
- Total received: ₹10,00,000.00 (distinct from award amount of ₹12,00,000.00)

### 4. `expenses.csv`
Fictional expenditure records for testing deterministic reconciliation rules:
- Posted valid expenses: ₹7,60,000.00
- Seeded test discrepancies:
  - `RULE-01` test: Duplicate invoice reference candidate
  - `RULE-02` test: Category overspend candidate
  - `RULE-03` test: Out-of-period expense candidate
  - `RULE-04` test: High-value expense lacking required evidence
