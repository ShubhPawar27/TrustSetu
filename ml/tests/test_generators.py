"""
ml/tests/test_generators.py — Tests for synthetic data generators
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "configs"))

import pytest
from ml.generators.base import SeededRNG, EXPENDITURE_CATEGORIES
from ml.generators.ngo_generator import NGOGenerator
from ml.generators.golden_fixture import build_golden_fixture, save_golden_fixture


class TestSeededRNG:
    def test_deterministic(self) -> None:
        rng1 = SeededRNG(42)
        rng2 = SeededRNG(42)
        vals1 = [rng1.uuid() for _ in range(5)]
        vals2 = [rng2.uuid() for _ in range(5)]
        assert vals1 == vals2

    def test_different_seeds_differ(self) -> None:
        rng1 = SeededRNG(42)
        rng2 = SeededRNG(43)
        assert rng1.uuid() != rng2.uuid()

    def test_uuid_valid(self) -> None:
        from uuid import UUID
        rng = SeededRNG(42)
        uid = rng.uuid()
        UUID(uid)  # Must not raise

    def test_decimal_amount_precision(self) -> None:
        rng = SeededRNG(42)
        amt = rng.decimal_amount(100, 1000)
        assert amt == amt.quantize(Decimal("0.01"))
        assert amt >= Decimal("100")
        assert amt <= Decimal("1000")

    def test_registration_number_fictional(self) -> None:
        rng = SeededRNG(42)
        reg = rng.registration_number()
        assert reg.startswith("SYNTH/")
        assert "/" in reg

    def test_sha256_deterministic(self) -> None:
        rng = SeededRNG(42)
        h1 = rng.sha256_placeholder("test_seed")
        h2 = rng.sha256_placeholder("test_seed")
        assert h1 == h2
        assert len(h1) == 64


class TestNGOGenerator:
    def test_generates_correct_count(self) -> None:
        gen = NGOGenerator(seed=42)
        orgs = gen.generate(10)
        assert len(orgs) == 10

    def test_all_synthetic(self) -> None:
        gen = NGOGenerator(seed=42)
        orgs = gen.generate(5)
        for org in orgs:
            assert org.is_synthetic is True

    def test_deterministic(self) -> None:
        gen1 = NGOGenerator(seed=42)
        gen2 = NGOGenerator(seed=42)
        orgs1 = gen1.generate(5)
        orgs2 = gen2.generate(5)
        assert [o.org_id for o in orgs1] == [o.org_id for o in orgs2]

    def test_no_real_gov_ids(self) -> None:
        gen = NGOGenerator(seed=42)
        orgs = gen.generate(50)
        for org in orgs:
            assert org.registration_number.startswith("SYNTH/")

    def test_dataset_version(self) -> None:
        gen = NGOGenerator(seed=42)
        orgs = gen.generate(3)
        for org in orgs:
            assert org.dataset_version == "15.1.0"


class TestGoldenFixture:
    def test_golden_amounts_exact(self) -> None:
        fixture = build_golden_fixture()
        assertions = fixture["assertions"]
        assert assertions["award"] == "1200000.00"
        assert assertions["received"] == "1000000.00"
        assert assertions["spent"] == "760000.00"
        assert assertions["remaining_award"] == "440000.00"
        assert assertions["remaining_received"] == "240000.00"
        assert assertions["undisbursed"] == "200000.00"

    def test_fixture_is_synthetic(self) -> None:
        fixture = build_golden_fixture()
        assert fixture["org"]["is_synthetic"] is True
        assert fixture["grant"]["is_synthetic"] is True
        for exp in fixture["expenditures"]:
            assert exp["is_synthetic"] is True

    def test_expenditure_total_exact(self) -> None:
        fixture = build_golden_fixture()
        total = sum(
            Decimal(str(e["amount"]))
            for e in fixture["expenditures"]
            if e["status"] == "posted"
        )
        assert total == Decimal("760000.00")

    def test_receipt_total_exact(self) -> None:
        fixture = build_golden_fixture()
        total = sum(Decimal(str(r["received_amount"])) for r in fixture["receipts"])
        assert total == Decimal("1000000.00")

    def test_save_and_reload(self, tmp_path: Path) -> None:
        output = tmp_path / "golden.json"
        saved = save_golden_fixture(output)
        import json
        reloaded = json.loads(output.read_text(encoding="utf-8"))
        assert reloaded["assertions"]["award"] == "1200000.00"
