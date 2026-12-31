# DATA_LEAKAGE_ASSESSMENT.md — Leakage Controls & Verification

**Version:** `15.1.0` · **Implementations:** `OrgGroupedSplitter`, `DocumentTemplateSplitter`, `FeatureEngineer`, `PublicCorpusBuilder`

---

## 1. Identified Leakage Risks & Mitigations

| Leakage Vector | Risk Description | Implemented Mitigation | Verification |
|---|---|---|---|
| **Org-level cross-split contamination** | Expenditures from the same NGO sharing patterns across `train` and `test` inflate metrics. | `OrgGroupedSplitter` assigns unique `org_id`s to disjoint 70/15/15 partitions before record assignment. | `leakage_detected=False` (`0` org overlaps across `small` 70/15/15 and `large` 700/150/150 orgs). |
| **Document template leakage** | Memorizing a single PDF template layout across splits overstates OCR/extraction generalization. | `DocumentTemplateSplitter` partitions by `template_family` (`71` / `15` / `14` split). | Verified in CLI `split --strategy template-grouped` and unit test `test_template_splitter`. |
| **Train/Test statistic leakage** | Computing category medians, MADs, or vocabulary indices across all splits leaks test distribution. | `FeatureEngineer.fit()` consumes `splits["train"]` **only** (`build-features`, `AnomalyResearchDatasetBuilder`). | Verified in CLI and `test_features_and_splitting.py` (unseen categories map to `6.0`, unseen orgs return `None`). |
| **Future-information leakage** | Using post-transaction dates to compute allocation utilization or frequency leaks future outcomes. | `F03` restricts sum to `expenditure_date <= exp_date`; `F07` restricts window to `[d - 30d, d)`. | Verified in `test_compute_all_12_features` (future `E3` excluded from `E2`'s utilization). |
| **Label leakage from review outcomes** | Using reviewer `resolved`/`escalated` decisions or future retractions as training targets. | Prohibited by schema and governance; AnomalyLab uses `injected_anomaly` scenarios only. | Enforced in `AnomalyFeatureRecord` and `DATA_GOVERNANCE.md`. |
| **Public/Private & Retraction leakage** | Serving `retracted`/`superseded` or private keys in AskJANVISHWAS retrieval corpus. | `PublicCorpusBuilder` requires `status == "published"` and filters via `PUBLIC_FIELD_ALLOWLIST`. | Verified `25/40` published exported; unit test asserts all `EXCLUDED_FIELDS` absent. |
