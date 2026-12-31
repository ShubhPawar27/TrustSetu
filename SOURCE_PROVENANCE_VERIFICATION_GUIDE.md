# SOURCE_PROVENANCE_VERIFICATION_GUIDE.md — Source Status & Reference Rules

## 1. Strict Source Status Semantics (`source_records` & `external_source_observations`)

| Status Code | Display Label | Who Can Assign | Meaning & Limitations |
|---|---|---|---|
| `NGO_SUBMITTED` | `NGO submitted` | `NGO_ADMIN`, `NGO_FINANCE`, external ref registration | Claim or identifier supplied by NGO; not verified independently. |
| `EXTERNAL_SOURCE_OBSERVED` | `External source observed` | Assigned `REVIEWER` | Reviewer manually observed official portal or authorized document on `observed_at`. Does NOT imply government audit seal. |
| `API_RETRIEVED` | `API retrieved` | Automated policy-authorized adapter only (never manual NGO entry) | Payload retrieved via verified integration adapter with SHA-256 checksum & timestamp; still subject to human review. |
| `REVIEWED_FOR_CONSISTENCY` | `Reviewed for consistency` | Assigned `REVIEWER` | Reviewer verified consistency across available documents and records. |
| `NOT_ASSESSED` | `Not assessed` | NGO / Reviewer / Default | Verification has not yet been performed. |
| `NOT_APPLICABLE` | `Not applicable` | Reviewer / Snapshot Policy | E.g., FCRA not applicable for strictly domestic NGO (`PRD BR-07`). |

## 2. Format Advisories & Ledger Non-Mutation

- `check_external_identifier_format` warns cleanly when Darpan IDs (`STATE/YYYY/NNNNNN`), FCRA numbers (`9–12` digits), or MCA CINs (`21`-char format) deviate from expected structure without rejecting valid regional exceptions.
- Re-syncing updated external records appends a new `ExternalSourceObservation` and links `superseded_by_id` on older observations cleanly while preserving full history.
- External values never overwrite `grants`, `funding_receipts`, or `expenditures`.
