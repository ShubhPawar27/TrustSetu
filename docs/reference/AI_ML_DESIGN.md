# AI/ML Technical Design — Evidence-Linked, Explainable and Permission-Aware

## 1. Important constraint

This is a research/prototype **assistance system**, not a fraud verdict tool, official legal compliance classifier or NGO 'trust score'. AI output cannot upgrade an NGO-submitted statement to independently verified fact. Use explainable deterministic checks as the base and document every model output's input, version and limitations.

## 2. AI component roadmap

| Component | Input | Output | Gate | MVP priority |
|---|---|---|---|---|
| `ProofExtract` | NGO-uploaded PDF/image | Suggested invoice fields, document page, extraction confidence | Human accepts/corrects before ledger entry | P1 |
| `DataQualityCheck` | Imports and document candidates | Missing fields, schema/type inconsistencies, suspected duplicates | Deterministic validation; never auto-accuse | P0 |
| `GrantTrace` | Grants, receipts, allocations, expenses | Versioned arithmetic reconciliation, traceable differences | Fixed Decimal accounting rules | P0 |
| `ExplainMyAlert` | A generated finding and linked evidence | Plain-language explanation and structured source references | No source → no fabricated statement | P0/P1 |
| `AskJANVISHWAS` | Public question or role-authorized request | Cited response about approved NGO disclosures | Pre-retrieval permission filter + post-answer citation check | P1 |
| `DisclosureGap` | Public snapshot coverage matrix | Informational disclosure indicators | No combined NGO legitimacy or fraud score | P0/P1 |
| `NarrativeDraft` | Reviewed metric table | Draft NGO report text with source anchors | Human review/publish approval | P1 |
| `AnomalyLab` | Sufficient de-identified finance history | Unusual transaction candidates for review | Dataset study, baselines and false-positive analysis | P2 |
| `ImpactSummary` | Reviewed project output observations | Cited summary of reported vs verified outputs | Never extrapolate proof of impact from spending alone | P2 |

## 3. Document processing pipeline

```mermaid
flowchart LR
  A[Private uploaded file] --> B[Type and malware screening]
  B --> C[Store original and SHA-256]
  C --> D{Has extractable text?}
  D -->|Yes| E[PDF text extraction]
  D -->|No| F[OCR with page provenance]
  E --> G[Field candidates and validation]
  F --> G
  G --> H[Human review and corrections]
  H --> I[Accepted structured evidence]
  I --> J[Reconciliation and case linking]
```

**Recommended tools:** PyMuPDF for text/PDF metadata, optional `pytesseract` for scans, Pydantic for typed field output, immutable document versions for source evidence. OCR alone cannot prove document authenticity, signatures or source validity. Fields should keep `value`, `source_document_version_id`, `page_number`, `confidence`, `extractor_version`, `confirmed_by`, `confirmed_at`.

## 4. Deterministic checks and rules engine

**Reference model:** `rule(id, version, parameter_set, inputs, expected, actual, delta, evidence_refs, created_at)`.  
Rules include invoice-reference duplicate, same amount/date/reference candidate, missing invoice under configured grant requirement, invalid currency, transaction outside period, negative amount without reversal type, grant category overspend and balance mismatch. Make periodicity and grant restrictions explicit.

**Explainability output example:**
> `Case DEMO-013`: A submitted expense row `EXP-18` and `EXP-29` share reference `INV-204` for this grant. The rule treats exact repeated references as potential duplicates for review; it does **not** establish duplicate payment. Please inspect the original invoice and any reversal entries.

The explanation should be generated deterministically from known data first. LLM rephrasing, if used, must preserve the amount, dates and uncertainty labels.

## 5. Statistical and ML anomaly experiments (not core claims)

### Research question
Does a robust statistical baseline or Isolation Forest prioritize unusual expenditure patterns better than a simple review threshold while maintaining acceptable false-positive burden on a usable NGO/grant dataset?

### Pipeline
1. Define lawful permitted source data; record missingness and sampling bias. Never access restricted donor or beneficiary details without consent and need.
2. Build features only from records allowed for research: log amount, grant/category-normalized amount, time gap, expense frequency per period, month, project budget utilization, ratio to peer category median. Do not use personally sensitive data or unvalidated reputational proxies.
3. Normalize category, grant type and period; do not compare unrelated NGOs without meaningful peer groups.
4. Split train/evaluation by time and organization/project where appropriate; prevent duplicate transaction leakage.
5. Baselines: rules; median/MAD robust outlier flags; configured amount thresholds.
6. Optional Isolation Forest `sklearn.ensemble.IsolationForest` benchmark after sample-size adequacy review.
7. Tune alert volume to a reviewer workload budget and track changes across seed/data versions.
8. Evaluate with vetted labels when available: precision at k, false positive count/rate, recall (only for suitably labelled cases), explanation quality, review minutes per case and failure modes.
9. Store `experiment_id`, `training_data_hash`, `model_version`, `params`, `evaluation_report`, `threshold` and `inference_as_of`.
10. The resulting score may influence `review_priority` but can never auto-reject funds, blacklist NGOs or make a public allegation.

**Synthetic evaluation limitation:** A benchmark with deliberately planted anomalies tests whether the system catches those constructed patterns, not whether it detects misconduct in the real world.

## 6. Scoped RAG assistant design

```mermaid
flowchart TD
  Q[Question + auth context] --> P[Resolve organization, project, visibility]
  P --> R[Permission-filtered records and approved public snapshot]
  R --> T[Retrieve allowed source fragments]
  T --> L[Generate constrained answer]
  L --> V[Verify citations and supported numeric claims]
  V --> X{Supported?}
  X -->|Yes| A[Show answer, citations, data dates and limitations]
  X -->|No| B[Abstain with missing evidence reason]
```

For public users, only materialized and approved public disclosures may be indexed. For authenticated users, retrieval must include tenant, project, grant, reviewer assignment and document classification filters **before** reading source text or embeddings. No AI prompt can be allowed to widen these permissions. Treat submitted PDFs as untrusted instructions; tools do not execute commands contained in document content.

**Safeguards:** numerical exactness validator; source/reference existence check; proof of source visibility; date and reporting-period validation; prompt-injection tests; personal data redaction; AI provider data-processing and retention review; minimal request logging; output cache partitioned by scope.

**Examples:**
- `What does Green Foundation disclose for education expenses in FY2025-26?` → cite the published metric and its source or abstain.
- `Was organization X fraudulent?` → do not infer criminality; discuss only neutral public disclosures and the limits of available information.
- `Why was case 143 flagged?` → only if caller assigned to case; cite rule, record IDs and review state.
- `Show all invoices from every NGO` → deny; no unrestricted cross-tenant retrieval.

## 7. Transparency indicator design

Make indicators **descriptive and interpretable**, e.g.:
- `profile_field_coverage`: number of configured identity fields published / number applicable.
- `funding_disclosure_periods`: number of available reported years, with explicit missing years.
- `expenditure_category_completeness`: categories with reportable values / configured reportable categories, if denominator is known.
- `project_disclosure_coverage`: published project summaries / relevant projects, only when complete project set is authorized for comparison.
- `source_freshness`: age of a named source observation, not a quality or misconduct verdict.
- `filing_information_availability`: published evidence of a relevant filing, **not** certification of compliance.

Do not average these into an opaque 'trustworthiness percentage'. When denominator or applicability is uncertain, show `not comparable` rather than fabricated precision.

## 8. Benchmarks and test harness

Test suites to automate:
- OCR mixed/rotated/incomplete invoice scans with human-correction records.
- Duplicate transaction aliases and valid recurring expenses that must not become guilty findings.
- Rule reference replay and exact currency/rounding boundary.
- Private records injected with malicious instructions; assistant never follows them.
- Retrieval questions in which public profile lacks an answer; abstention required.
- Cross-tenant and cross-donor queries to documents and embeddings.
- Numeric hallucination checks on synthetic published amounts.
- Reviewer comprehension: can evaluators identify why a case was flagged?

**Implementation order:** evidence ingestion → deterministic checks → reviewer UI → publication safety → simple role-aware source-based answers → OCR → robust statistical analysis → conditional ML experiment.
