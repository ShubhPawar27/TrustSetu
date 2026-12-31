"""
ml/tests/test_eval_datasets_and_mlops.py — Tests for public corpus, ExplainMyAlert,
AnomalyLab research dataset, MLOps metrics, registry, and pipeline CLI.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "configs"))

import pytest
from click.testing import CliRunner

from ml.contracts.schemas import PublicSnapshotRecord
from ml.retrieval.public_corpus import PublicCorpusBuilder, EXCLUDED_FIELDS
from ml.explanation.evaluation_dataset import ExplainMyAlertDatasetBuilder
from ml.anomaly.research_dataset import AnomalyResearchDatasetBuilder
from ml.generators.ngo_generator import NGOGenerator
from ml.generators.financial_generator import FinancialGenerator
from ml.generators.correction_generator import CorrectionGenerator
from ml.evaluation.explanation_metrics import evaluate_explanation_cases, non_accusatory_check
from ml.evaluation.mlops_metrics import check_reproducibility, measure_latency, verify_artifact_checksums
from ml.experiments.tracker import ExperimentTracker
from ml.registry.manifest_registry import ManifestRegistry
from configs.generation_config import get_profile
from ml.scripts.pipeline import cli


class TestPublicCorpusExclusion:
    def test_excludes_retracted_superseded_and_private_fields(self) -> None:
        snaps = [
            PublicSnapshotRecord(
                snapshot_id="00000000-0000-4000-8000-000000000001",
                org_id="00000000-0000-4000-8000-000000000010",
                org_name="Asha Foundation", sector="education", state="Maharashtra",
                reporting_period_start=date(2023, 1, 1), reporting_period_end=date(2023, 12, 31),
                publication_date=date(2024, 1, 10), status="published", version=1,
                total_award=Decimal("100000.00"), total_received=Decimal("80000.00"),
                total_spent=Decimal("50000.00"), remaining_award=Decimal("50000.00"),
                remaining_received=Decimal("30000.00"), project_count=1, grant_count=1,
                is_synthetic=True, dataset_version="15.1.0", source_provenance="test",
            ),
            PublicSnapshotRecord(
                snapshot_id="00000000-0000-4000-8000-000000000002",
                org_id="00000000-0000-4000-8000-000000000011",
                org_name="Hidden Retracted Org", sector="health", state="Karnataka",
                reporting_period_start=date(2023, 1, 1), reporting_period_end=date(2023, 12, 31),
                publication_date=date(2024, 1, 10), status="retracted", version=1,
                total_award=Decimal("200000.00"), total_received=Decimal("200000.00"),
                total_spent=Decimal("100000.00"), remaining_award=Decimal("100000.00"),
                remaining_received=Decimal("100000.00"), project_count=1, grant_count=1,
                is_synthetic=True, dataset_version="15.1.0", source_provenance="test",
            ),
        ]
        builder = PublicCorpusBuilder()
        corpus = builder.build_corpus(snaps)
        assert len(corpus) == 1
        assert corpus[0]["org_name"] == "Asha Foundation"
        for field in EXCLUDED_FIELDS:
            assert field not in corpus[0]

        qa = builder.generate_qa_cases(snaps, n_per_snapshot=10)
        assert any(c.expected_abstention for c in qa)
        assert any(c.prompt_injection_attempt and c.expected_abstention for c in qa)


class TestExplainMyAlertDataset:
    def test_rule_coverage_and_adversarial_detection(self) -> None:
        builder = ExplainMyAlertDatasetBuilder(seed=314)
        findings = builder.build_synthetic_findings(n_per_rule=2)
        cases = builder.build_evaluation_cases(findings)

        clean_cases = [c for c in cases if c.get("expected_non_accusatory", True) and "ea_adv_" not in c["case_id"]]
        eval_res = evaluate_explanation_cases(clean_cases)
        assert eval_res["mean_numerical_correctness"] == 1.0
        assert eval_res["mean_source_accuracy"] == 1.0
        assert eval_res["accusatory_flag_count"] == 0

        adv = [c for c in cases if c["case_id"] == "ea_adv_001_accusatory"][0]
        assert non_accusatory_check(adv["explanation_text"])["is_non_accusatory"] is False


class TestAnomalyResearchAndCorrections:
    def test_correction_chains_and_research_dataset(self) -> None:
        cfg = get_profile("small")
        orgs = NGOGenerator(seed=10).generate(12)
        fg = FinancialGenerator(cfg)
        projects = fg.generate_projects(orgs)
        grants = fg.generate_grants(projects)
        receipts = fg.generate_receipts(grants)
        allocs = fg.generate_allocations(grants)
        exps = fg.generate_expenditures(grants, allocs, anomaly_rate=0.0, correction_rate=0.0)

        corr_gen = CorrectionGenerator(seed=77)
        exps_with_corr, n_corr = corr_gen.apply_expenditure_corrections(exps, correction_rate=0.2)
        assert n_corr > 0
        assert any(e.status == "superseded" and e.superseded_by is not None for e in exps_with_corr)

        bundle = AnomalyResearchDatasetBuilder(seed=55).build(
            exps_with_corr,
            [g.model_dump(mode="json") for g in grants],
            [r.model_dump(mode="json") for r in receipts],
            [a.model_dump(mode="json") for a in allocs],
            n_inject=10,
        )
        assert bundle["leakage_check"]["leakage_detected"] is False
        total_injected = sum(c["injected_anomaly"] for c in bundle["label_counts"].values())
        assert total_injected > 0


class TestMLOpsAndRegistry:
    def test_reproducibility_latency_and_registry(self, tmp_path: Path) -> None:
        rep = check_reproducibility(lambda: [o.org_id for o in NGOGenerator(seed=42).generate(5)])
        assert rep["is_reproducible"] is True

        lat = measure_latency(lambda: NGOGenerator(seed=42).generate(5), repeats=3)
        assert lat["p50_ms"] >= 0.0

        art = tmp_path / "artifact.json"
        art.write_text('{"ok": true}', encoding="utf-8")
        reg = ManifestRegistry(tmp_path / "reg")
        entry = reg.register("ds", "15.1.0", "test", art, "15.1.0")
        assert reg.verify_entry("ds", "15.1.0") is True
        assert verify_artifact_checksums([{"path": str(art), "sha256": entry["artifact_checksum"]}])["all_valid"] is True

        tracker = ExperimentTracker(tmp_path / "exp")
        run_path = tracker.record_run("exp_001", "anomaly_lab", "15.1.0", entry["artifact_checksum"], "15.1.0", 42, {"pr_auc": 0.0})
        assert run_path.exists()

    def test_cli_help_runs(self) -> None:
        runner = CliRunner()
        res = runner.invoke(cli, ["--help"])
        assert res.exit_code == 0
        assert "generate-financial" in res.output
