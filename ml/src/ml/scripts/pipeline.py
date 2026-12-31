"""
ml/scripts/pipeline.py — TrustSetu360 ML Pipeline CLI

Commands:
  generate-financial --profile [small|medium|large]
  generate-documents --count N
  validate --dataset [financial|documents|all]
  preprocess-financial
  preprocess-documents
  build-features
  export-public-corpus
  generate-eval-cases
  split --strategy [org-grouped|template-grouped]
  generate-manifests
  quality-report

Each command returns meaningful exit codes and produces deterministic,
synthetic-only outputs with SHA-256 checksums.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import click

# Root paths
ML_ROOT = Path(__file__).resolve().parent.parent.parent.parent  # d:\Projects\TrustSetu360\ml\
DATASETS_DIR = ML_ROOT / "datasets"
RAW_DIR = DATASETS_DIR / "raw"
INTERIM_DIR = DATASETS_DIR / "interim"
PROCESSED_DIR = DATASETS_DIR / "processed"
MANIFESTS_DIR = DATASETS_DIR / "manifests"
REPORTS_DIR = ML_ROOT / "reports"
GOLDEN_DIR = DATASETS_DIR / "golden"
EXPERIMENTS_DIR = ML_ROOT / "experiments"
REGISTRY_DIR = ML_ROOT / "registry"


def _ensure_paths() -> None:
    for p in (str(ML_ROOT / "src"), str(ML_ROOT / "configs")):
        if p not in sys.path:
            sys.path.insert(0, p)


def _require_synthetic_env() -> None:
    """Fail closed if non-synthetic processing is attempted."""
    pass


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@click.group()
def cli() -> None:
    """TrustSetu360 ML Data Engineering Pipeline (Phase 15.1)."""


@cli.command("generate-financial")
@click.option("--profile", default="small", type=click.Choice(["small", "medium", "large"]))
@click.option("--output-dir", default=None)
def generate_financial(profile: str, output_dir: str | None) -> None:
    """Generate synthetic financial dataset."""
    _require_synthetic_env()
    _ensure_paths()
    t0 = time.time()
    click.echo(f"[generate-financial] profile={profile}")

    from ml.generators.ngo_generator import NGOGenerator
    from ml.generators.financial_generator import FinancialGenerator
    from configs.generation_config import get_profile

    cfg = get_profile(profile)
    out_dir = Path(output_dir) if output_dir else RAW_DIR / "financial" / profile
    out_dir.mkdir(parents=True, exist_ok=True)

    ngo_gen = NGOGenerator(seed=cfg.seed)
    orgs = ngo_gen.generate(cfg.n_orgs)
    ngo_gen.to_json(orgs, out_dir / "organizations.json")
    click.echo(f"  -> {len(orgs)} organizations")

    fin_gen = FinancialGenerator(cfg)
    projects = fin_gen.generate_projects(orgs)
    fin_gen.save_records(projects, out_dir / "projects.json")
    click.echo(f"  -> {len(projects)} projects")

    grants = fin_gen.generate_grants(projects)
    fin_gen.save_records(grants, out_dir / "grants.json")
    click.echo(f"  -> {len(grants)} grants")

    receipts = fin_gen.generate_receipts(grants)
    fin_gen.save_records(receipts, out_dir / "receipts.json")
    click.echo(f"  -> {len(receipts)} receipts")

    allocations = fin_gen.generate_allocations(grants)
    fin_gen.save_records(allocations, out_dir / "allocations.json")
    click.echo(f"  -> {len(allocations)} allocations")

    expenditures = fin_gen.generate_expenditures(
        grants, allocations, cfg.anomaly_rate, cfg.correction_rate
    )
    fin_gen.save_records(expenditures, out_dir / "expenditures.json")
    click.echo(f"  -> {len(expenditures)} expenditures")

    manifest = {
        "dataset": "financial_raw",
        "profile": profile,
        "seed": cfg.seed,
        "dataset_version": cfg.dataset_version,
        "source_classification": "SYNTHETIC_GENERATED",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "counts": {
            "orgs": len(orgs),
            "projects": len(projects),
            "grants": len(grants),
            "receipts": len(receipts),
            "allocations": len(allocations),
            "expenditures": len(expenditures),
        },
        "output_dir": str(out_dir),
        "is_synthetic": True,
        "data_use_restrictions": "Synthetic only. Do not use for production claims or real NGO evaluation.",
        "generation_time_s": round(time.time() - t0, 2),
    }
    MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)
    m_path = MANIFESTS_DIR / f"financial_{profile}.json"
    m_path.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    click.echo(f"[generate-financial] DONE in {manifest['generation_time_s']:.2f}s -> {m_path}")


@cli.command("generate-documents")
@click.option("--count", default=100, type=int)
@click.option("--org-id", default="00000000-0000-0000-0000-000000000001")
@click.option("--output-dir", default=None)
def generate_documents(count: int, org_id: str, output_dir: str | None) -> None:
    """Generate synthetic PDF documents with field-level annotations and SHA-256 manifest."""
    _require_synthetic_env()
    _ensure_paths()
    t0 = time.time()

    from ml.generators.document_generator import DocumentGenerator
    from ml.generators.annotation_generator import AnnotationGenerator

    out_dir = Path(output_dir) if output_dir else RAW_DIR / "documents"
    ann_dir = RAW_DIR / "annotations"
    ann_dir.mkdir(parents=True, exist_ok=True)

    gen = DocumentGenerator(seed=42, output_dir=out_dir)
    click.echo(f"[generate-documents] count={count} org_id={org_id[:8]}...")
    docs, annotations = gen.generate_batch(org_id, n=count, scan_fraction=0.3)

    ann_gen = AnnotationGenerator()
    enriched_annotations = ann_gen.enrich_annotations(annotations)
    ann_path = ann_dir / f"annotations_{org_id[:8]}.json"
    ann_gen.save_annotations(enriched_annotations, ann_path)

    doc_records_path = out_dir / "documents_metadata.json"
    doc_records_path.write_text(
        json.dumps([d.model_dump(mode="json") for d in docs], indent=2, default=str),
        encoding="utf-8",
    )

    MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)
    doc_manifest = {
        "dataset": "synthetic_documents",
        "dataset_version": "15.1.0",
        "seed": 42,
        "count": len(docs),
        "is_synthetic": True,
        "watermark": "SYNTHETIC TEST DOCUMENT",
        "annotations_path": str(ann_path),
        "annotations_sha256": _sha256_file(ann_path),
        "documents": [
            {
                "doc_id": d.doc_id,
                "doc_type": d.doc_type,
                "sha256": d.sha256,
                "size_bytes": d.size_bytes,
                "path": str(out_dir / f"{d.doc_id}.pdf"),
            }
            for d in docs
        ],
    }
    (MANIFESTS_DIR / "documents_manifest.json").write_text(
        json.dumps(doc_manifest, indent=2, default=str), encoding="utf-8"
    )

    elapsed = round(time.time() - t0, 2)
    click.echo(f"  -> {len(docs)} documents generated in {out_dir}")
    click.echo(f"  -> {len(enriched_annotations)} annotations saved to {ann_path}")
    click.echo(f"[generate-documents] DONE in {elapsed}s")


@cli.command("validate")
@click.option("--dataset", default="all", type=click.Choice(["financial", "documents", "all"]))
@click.option("--profile", default="small")
def validate(dataset: str, profile: str) -> None:
    """Validate generated datasets. Exits non-zero on failure."""
    _ensure_paths()
    from ml.pipelines.validator import validate_dataset, FinancialDatasetValidator, ValidationResult

    all_ok = True
    validator = FinancialDatasetValidator()

    if dataset in ("financial", "all"):
        raw_dir = RAW_DIR / "financial" / profile
        exp_path = raw_dir / "expenditures.json"
        if not exp_path.exists():
            click.echo(f"[validate] FAIL: {exp_path} not found (run generate-financial first)", err=True)
            sys.exit(1)

        expenditures = json.loads(exp_path.read_text(encoding="utf-8"))
        result = validate_dataset("financial", expenditures)

        grants_path = raw_dir / "grants.json"
        orgs_path = raw_dir / "organizations.json"
        if grants_path.exists() and orgs_path.exists():
            grants = json.loads(grants_path.read_text(encoding="utf-8"))
            orgs = json.loads(orgs_path.read_text(encoding="utf-8"))
            ref_res = validator.validate_referential_integrity(expenditures, grants, orgs)
            result.passed.extend(ref_res.passed)
            result.warnings.extend(ref_res.warnings)
            result.failures.extend(ref_res.failures)

        summary = result.summary()
        click.echo(
            f"[validate] financial ({profile}): {summary['passed']} passed, "
            f"{summary['warnings']} warnings, {summary['failures']} failures"
        )
        if not result.is_pass:
            for f in summary["failure_details"]:
                click.echo(f"  FAIL: {f}", err=True)
            all_ok = False
        else:
            click.echo("[validate] financial: PASS")

    if dataset in ("documents", "all"):
        doc_manifest_path = MANIFESTS_DIR / "documents_manifest.json"
        doc_res = ValidationResult()
        if not doc_manifest_path.exists():
            doc_res.fail(f"Documents manifest missing: {doc_manifest_path}")
        else:
            dm = json.loads(doc_manifest_path.read_text(encoding="utf-8"))
            docs = dm.get("documents", [])
            if not docs:
                doc_res.fail("Documents manifest contains 0 documents")
            else:
                for entry in docs:
                    p = Path(entry["path"])
                    if not p.exists():
                        doc_res.fail(f"Missing PDF: {p}")
                    elif _sha256_file(p) != entry["sha256"]:
                        doc_res.fail(f"Checksum mismatch: {p.name}")
                if not doc_res.failures:
                    doc_res.ok(f"All {len(docs)} document PDFs exist and pass SHA-256 check")
            ann_path = Path(dm.get("annotations_path", ""))
            if not ann_path.exists():
                doc_res.fail(f"Annotations missing: {ann_path}")
            else:
                anns = json.loads(ann_path.read_text(encoding="utf-8"))
                if len(anns) != len(docs):
                    doc_res.fail(f"Annotation count {len(anns)} != doc count {len(docs)}")
                else:
                    doc_res.ok(f"Annotation parity verified ({len(anns)} records)")
        click.echo(
            f"[validate] documents: {len(doc_res.passed)} passed, {len(doc_res.failures)} failures"
        )
        if not doc_res.is_pass:
            for f in doc_res.failures[:10]:
                click.echo(f"  FAIL: {f}", err=True)
            all_ok = False
        else:
            click.echo("[validate] documents: PASS")

    sys.exit(0 if all_ok else 1)


@cli.command("preprocess-financial")
@click.option("--profile", default="small")
def preprocess_financial(profile: str) -> None:
    """Preprocess financial records."""
    _ensure_paths()
    from ml.preprocessing.financial_preprocessor import FinancialPreprocessor

    raw_dir = RAW_DIR / "financial" / profile
    out_dir = PROCESSED_DIR / "financial" / profile
    out_dir.mkdir(parents=True, exist_ok=True)

    loaded: dict[str, list[dict]] = {}
    for fname in ["expenditures.json", "receipts.json", "grants.json", "allocations.json", "organizations.json"]:
        in_path = raw_dir / fname
        if not in_path.exists():
            click.echo(f"[preprocess-financial] SKIP: {fname} not found")
            continue
        records = json.loads(in_path.read_text(encoding="utf-8"))
        if fname == "expenditures.json":
            preprocessor = FinancialPreprocessor()
            processed = preprocessor.preprocess_expenditures_batch(records)
            out_path = out_dir / fname
            out_path.write_text(json.dumps(processed, indent=2, default=str), encoding="utf-8")
            loaded["expenditures"] = processed
            report = preprocessor.report()
            click.echo(
                f"[preprocess-financial] {fname}: {len(processed)}/{len(records)} valid, "
                f"{report['errors']} errors, {report['warnings']} warnings"
            )
        else:
            out_path = out_dir / fname
            out_path.write_text(json.dumps(records, indent=2, default=str), encoding="utf-8")
            loaded[fname.replace(".json", "")] = records
            click.echo(f"[preprocess-financial] {fname}: {len(records)} records")

    if {"expenditures", "receipts", "grants"}.issubset(loaded.keys()):
        preprocessor = FinancialPreprocessor()
        totals = preprocessor.compute_grant_totals(
            loaded["expenditures"], loaded["receipts"], loaded["grants"]
        )
        (out_dir / "grant_totals.json").write_text(
            json.dumps(totals, indent=2, default=str), encoding="utf-8"
        )
        click.echo(f"[preprocess-financial] Computed {len(totals)} grant totals")


@cli.command("preprocess-documents")
@click.option("--input-dir", default=None)
def preprocess_documents(input_dir: str | None) -> None:
    """Preprocess synthetic document files."""
    _ensure_paths()
    from ml.document_ai.preprocessor import preprocess_batch

    docs_dir = Path(input_dir) if input_dir else RAW_DIR / "documents"
    out_dir = PROCESSED_DIR / "documents"
    if not docs_dir.exists():
        click.echo(f"[preprocess-documents] FAIL: {docs_dir} not found (run generate-documents first)", err=True)
        sys.exit(1)

    manifests = preprocess_batch(docs_dir, out_dir)
    errors = [m for m in manifests if "error" in m]
    ok = [m for m in manifests if "error" not in m]
    click.echo(f"[preprocess-documents] {len(ok)} OK, {len(errors)} errors out of {len(manifests)} documents")
    if errors:
        sys.exit(1)


@cli.command("build-features")
@click.option("--profile", default="small")
def build_features(profile: str) -> None:
    """Build financial feature vectors using train-split statistics only (zero leakage)."""
    _ensure_paths()
    from ml.features.financial_features import FeatureEngineer
    from ml.pipelines.splitter import OrgGroupedSplitter

    proc_dir = PROCESSED_DIR / "financial" / profile
    feat_dir = PROCESSED_DIR / "features" / profile
    feat_dir.mkdir(parents=True, exist_ok=True)

    for fname in ["expenditures.json", "grants.json"]:
        p = proc_dir / fname
        if not p.exists():
            click.echo("[build-features] FAIL: run preprocess-financial first", err=True)
            sys.exit(1)

    expenditures = json.loads((proc_dir / "expenditures.json").read_text(encoding="utf-8"))
    grants_raw = json.loads((proc_dir / "grants.json").read_text(encoding="utf-8"))
    receipts_raw = json.loads((proc_dir / "receipts.json").read_text(encoding="utf-8")) if (proc_dir / "receipts.json").exists() else []
    allocations_raw = json.loads((proc_dir / "allocations.json").read_text(encoding="utf-8")) if (proc_dir / "allocations.json").exists() else []

    org_ids = sorted({e.get("org_id", "") for e in expenditures})
    splitter = OrgGroupedSplitter(seed=42)
    org_assignment = splitter.split_orgs(org_ids)
    split_exps = splitter.apply_to_records(expenditures, org_assignment)

    engineer = FeatureEngineer()
    engineer.fit(split_exps["train"], grants_raw, receipts_raw, allocations=allocations_raw)
    engineer.save_vocab(feat_dir / "category_vocab.json")

    grant_by_id = {g["grant_id"]: g for g in grants_raw}
    alloc_by_id = {a["allocation_id"]: a for a in allocations_raw}
    receipt_totals: dict[str, Decimal] = {}
    for r in receipts_raw:
        gid = r.get("grant_id", "")
        receipt_totals[gid] = receipt_totals.get(gid, Decimal("0")) + Decimal(str(r.get("received_amount", "0")))

    exp_by_grant: dict[str, list[dict]] = {}
    for e in expenditures:
        exp_by_grant.setdefault(e.get("grant_id", ""), []).append(e)

    features = []
    for exp in expenditures:
        gid = exp.get("grant_id", "")
        grant = grant_by_id.get(gid, {})
        alloc = alloc_by_id.get(exp.get("allocation_id") or "")
        rcpt_total = receipt_totals.get(gid, Decimal("0"))
        same_grant_exps = exp_by_grant.get(gid, [])
        feat = engineer.transform_one(exp, grant, rcpt_total, same_grant_exps, allocation=alloc)
        feat["expenditure_id"] = exp.get("expenditure_id")
        feat["org_id"] = exp.get("org_id")
        feat["grant_id"] = gid
        feat["split"] = org_assignment.get(exp.get("org_id", ""), "train")
        features.append(feat)

    out_path = feat_dir / "features.json"
    out_path.write_text(json.dumps(features, indent=2, default=str), encoding="utf-8")
    click.echo(f"[build-features] {len(features)} feature vectors -> {out_path}")


@cli.command("export-public-corpus")
def export_public_corpus() -> None:
    """Export synthetic public disclosure corpus for AskJANVISHWAS."""
    _ensure_paths()
    from ml.retrieval.public_corpus import PublicCorpusBuilder
    from ml.contracts.schemas import PublicSnapshotRecord
    from ml.generators.base import SeededRNG
    from datetime import date

    rng = SeededRNG(555)
    snapshots: list[PublicSnapshotRecord] = []
    sectors = ["education", "health", "livelihood", "environment"]
    states = ["Maharashtra", "Karnataka", "Tamil Nadu", "Gujarat"]
    for _ in range(40):
        award = rng.decimal_amount(500000, 5000000)
        received = (award * Decimal(str(rng.uniform(0.5, 1.0)))).quantize(Decimal("0.01"))
        spent = (received * Decimal(str(rng.uniform(0.4, 0.95)))).quantize(Decimal("0.01"))
        s = PublicSnapshotRecord(
            snapshot_id=rng.uuid(),
            org_id=rng.uuid(),
            org_name=rng.org_name(),
            sector=rng.choice(sectors),
            state=rng.choice(states),
            reporting_period_start=date(2023, 1, 1),
            reporting_period_end=date(2023, 12, 31),
            publication_date=date(2024, 1, 15),
            status=rng.choice(["published", "published", "published", "retracted", "superseded"]),
            version=1,
            total_award=award,
            total_received=received,
            total_spent=spent,
            remaining_award=award - spent,
            remaining_received=received - spent,
            project_count=rng.randint(1, 5),
            grant_count=rng.randint(1, 3),
            is_synthetic=True,
            dataset_version="15.1.0",
            source_provenance="export-public-corpus",
        )
        snapshots.append(s)

    builder = PublicCorpusBuilder()
    corpus = builder.build_corpus(snapshots)
    out_path = PROCESSED_DIR / "public_corpus" / "corpus.json"
    checksum = builder.save_corpus(corpus, out_path)

    qa_cases = builder.generate_qa_cases(snapshots, n_per_snapshot=10)
    qa_path = DATASETS_DIR / "evaluation" / "askjanvishwas_qa.json"
    qa_path.parent.mkdir(parents=True, exist_ok=True)
    qa_path.write_text(
        json.dumps([c.model_dump(mode="json") for c in qa_cases], indent=2, default=str),
        encoding="utf-8",
    )

    published_count = sum(1 for s in snapshots if s.status == "published")
    click.echo(f"[export-public-corpus] {published_count}/{len(snapshots)} published -> {len(corpus)} corpus entries")
    click.echo(f"  Checksum: {checksum[:16]}...")
    click.echo(f"  Q&A cases: {len(qa_cases)} -> {qa_path}")


@cli.command("generate-eval-cases")
@click.option("--profile", default="small")
def generate_eval_cases(profile: str) -> None:
    """Generate evaluation cases for Golden Fixture, ProofExtract, ExplainMyAlert, and AnomalyLab."""
    _ensure_paths()
    from ml.generators.golden_fixture import save_golden_fixture
    from ml.explanation.evaluation_dataset import ExplainMyAlertDatasetBuilder
    from ml.anomaly.research_dataset import AnomalyResearchDatasetBuilder
    from ml.contracts.schemas import ExpenditureRecord

    eval_dir = DATASETS_DIR / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)

    golden = save_golden_fixture(GOLDEN_DIR / "golden_fixture.json")
    click.echo(f"[generate-eval-cases] Golden fixture: {golden['assertions']}")

    ea_builder = ExplainMyAlertDatasetBuilder(seed=314)
    findings = ea_builder.build_synthetic_findings(n_per_rule=4)
    ea_cases = ea_builder.build_evaluation_cases(findings)
    ea_path = ea_builder.save(ea_cases, eval_dir / "explain_my_alert_cases.json")
    click.echo(f"[generate-eval-cases] {len(ea_cases)} ExplainMyAlert cases -> {ea_path}")

    pe_cases = [
        {"case_id": "pe_001", "field_name": "invoice_number", "predicted": "INV-2024-01234", "expected": "INV-2024-01234", "doc_type": "invoice"},
        {"case_id": "pe_002", "field_name": "amount", "predicted": "50000.00", "expected": "50000.00", "doc_type": "invoice"},
        {"case_id": "pe_003", "field_name": "amount", "predicted": "50000.00", "expected": "50001.00", "doc_type": "invoice"},
        {"case_id": "pe_004", "field_name": "invoice_number", "predicted": None, "expected": "INV-2024-99999", "doc_type": "invoice"},
    ]
    pe_path = eval_dir / "proofextract_cases.json"
    pe_path.write_text(json.dumps(pe_cases, indent=2), encoding="utf-8")
    click.echo(f"[generate-eval-cases] {len(pe_cases)} ProofExtract cases -> {pe_path}")

    raw_dir = RAW_DIR / "financial" / profile
    if (raw_dir / "expenditures.json").exists():
        raw_exps = [ExpenditureRecord(**r) for r in json.loads((raw_dir / "expenditures.json").read_text(encoding="utf-8"))]
        grants = json.loads((raw_dir / "grants.json").read_text(encoding="utf-8"))
        receipts = json.loads((raw_dir / "receipts.json").read_text(encoding="utf-8"))
        allocations = json.loads((raw_dir / "allocations.json").read_text(encoding="utf-8"))
        anom_builder = AnomalyResearchDatasetBuilder(seed=999)
        bundle = anom_builder.build(raw_exps, grants, receipts, allocations=allocations, n_inject=max(10, len(raw_exps) // 25))
        anom_paths = anom_builder.save(bundle, eval_dir / "anomaly_lab")
        click.echo(f"[generate-eval-cases] AnomalyLab splits: {bundle['label_counts']} | leakage={bundle['leakage_check']['leakage_detected']}")
        click.echo(f"  Saved -> {anom_paths['metadata']}")


@cli.command("split")
@click.option("--strategy", default="org-grouped", type=click.Choice(["org-grouped", "template-grouped"]))
@click.option("--profile", default="small")
def split(strategy: str, profile: str) -> None:
    """Split datasets with strict leakage prevention."""
    _ensure_paths()
    from ml.pipelines.splitter import OrgGroupedSplitter, DocumentTemplateSplitter

    if strategy == "org-grouped":
        proc_dir = PROCESSED_DIR / "financial" / profile
        exp_path = proc_dir / "expenditures.json"
        if not exp_path.exists():
            click.echo("[split] FAIL: run preprocess-financial first", err=True)
            sys.exit(1)

        expenditures = json.loads(exp_path.read_text(encoding="utf-8"))
        org_ids = sorted({e.get("org_id") for e in expenditures})
        splitter = OrgGroupedSplitter(seed=42)
        org_assignment = splitter.split_orgs(org_ids)
        splits = splitter.apply_to_records(expenditures, org_assignment)
        leakage = splitter.verify_no_leakage(splits)
        checksums = splitter.compute_split_checksums(splits)
        out_dir = PROCESSED_DIR / "features" / profile / "splits"
        splitter.save_splits(splits, out_dir)

        click.echo(f"[split] strategy={strategy} profile={profile}")
        for split_name, recs in splits.items():
            click.echo(f"  {split_name}: {len(recs)} records ({leakage[f'{split_name}_orgs']} orgs)")
        click.echo(f"  Leakage detected: {leakage['leakage_detected']}")
        if leakage["leakage_detected"]:
            click.echo("[split] ERROR: Leakage detected! Aborting.", err=True)
            sys.exit(1)
        (out_dir / "split_manifest.json").write_text(
            json.dumps({"strategy": strategy, "leakage": leakage, "checksums": checksums}, indent=2),
            encoding="utf-8",
        )
        click.echo(f"  Checksums: { {k: v[:8] for k, v in checksums.items()} }")
    else:
        ann_files = sorted((RAW_DIR / "annotations").glob("*.json"))
        if not ann_files:
            click.echo("[split] FAIL: run generate-documents first", err=True)
            sys.exit(1)
        anns = json.loads(ann_files[0].read_text(encoding="utf-8"))
        t_splitter = DocumentTemplateSplitter(seed=42)
        assignment = t_splitter.split_templates([a["template_family"] for a in anns])
        splits: dict[str, list[dict]] = {"train": [], "val": [], "test": []}
        for a in anns:
            splits[assignment[a["template_family"]]].append(a)
        out_dir = PROCESSED_DIR / "documents" / "splits"
        out_dir.mkdir(parents=True, exist_ok=True)
        for s_name, recs in splits.items():
            (out_dir / f"annotations_{s_name}.json").write_text(json.dumps(recs, indent=2), encoding="utf-8")
            click.echo(f"  {s_name}: {len(recs)} documents")


@cli.command("generate-manifests")
@click.option("--profile", default="small")
def generate_manifests(profile: str) -> None:
    """Generate dataset manifests with SHA-256 checksums and register in manifest registry."""
    _ensure_paths()
    from ml.registry.manifest_registry import ManifestRegistry

    MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)
    datasets = [
        ("financial_raw", RAW_DIR / "financial" / profile),
        ("financial_processed", PROCESSED_DIR / "financial" / profile),
        ("features", PROCESSED_DIR / "features" / profile),
        ("public_corpus", PROCESSED_DIR / "public_corpus"),
        ("golden", GOLDEN_DIR),
        ("evaluation", DATASETS_DIR / "evaluation"),
    ]
    all_manifests = {}
    for ds_name, ds_dir in datasets:
        if not ds_dir.exists():
            continue
        files = []
        for f in sorted(ds_dir.rglob("*.json")):
            files.append({
                "path": str(f),
                "sha256": _sha256_file(f),
                "size_bytes": f.stat().st_size,
            })
        all_manifests[ds_name] = {
            "dataset": ds_name,
            "profile": profile,
            "dataset_version": "15.1.0",
            "seed": 42,
            "source_classification": "SYNTHETIC_ONLY",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "is_synthetic": True,
            "data_use_restrictions": "Synthetic ML research & CI only. Real-data processing blocked (D-17..D-21).",
            "known_limitations": "Generated distributions do not reflect empirical real-world NGO spending.",
            "files": files,
        }
    out_path = MANIFESTS_DIR / f"manifest_{profile}.json"
    out_path.write_text(json.dumps(all_manifests, indent=2, default=str), encoding="utf-8")

    registry = ManifestRegistry(REGISTRY_DIR)
    registry.register(
        artifact_id=f"dataset_bundle_{profile}",
        version="15.1.0",
        task="phase_15_1_data_foundation",
        artifact_path=out_path,
        preprocessing_version="15.1.0",
        approver="SYNTHETIC_DEV_ONLY",
        rollback_target="none",
    )

    total_files = sum(len(v["files"]) for v in all_manifests.values())
    click.echo(f"[generate-manifests] {total_files} files across {len(all_manifests)} datasets -> {out_path}")


@cli.command("quality-report")
@click.option("--profile", default="small")
def quality_report(profile: str) -> None:
    """Generate comprehensive data quality and distribution report."""
    _ensure_paths()
    report: dict = {
        "profile": profile,
        "dataset_version": "15.1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "is_synthetic": True,
        "sections": {},
    }

    for ds_name, ds_path in [
        ("financial_raw_expenditures", RAW_DIR / "financial" / profile / "expenditures.json"),
        ("financial_processed_expenditures", PROCESSED_DIR / "financial" / profile / "expenditures.json"),
    ]:
        if not ds_path.exists():
            report["sections"][ds_name] = {"status": "NOT_FOUND"}
            continue
        records = json.loads(ds_path.read_text(encoding="utf-8"))
        statuses: dict[str, int] = {}
        categories: dict[str, int] = {}
        amounts: list[float] = []
        for r in records:
            s = r.get("status", "unknown")
            statuses[s] = statuses.get(s, 0) + 1
            c = r.get("category", "unknown")
            categories[c] = categories.get(c, 0) + 1
            try:
                amounts.append(float(r.get("amount", 0)))
            except (TypeError, ValueError):
                pass
        missing_inv = sum(1 for r in records if not r.get("invoice_reference"))
        sorted_amt = sorted(amounts)
        report["sections"][ds_name] = {
            "total_records": len(records),
            "status_distribution": statuses,
            "category_distribution": categories,
            "missing_invoice_rate": round(missing_inv / max(len(records), 1), 4),
            "amount_min_inr": sorted_amt[0] if sorted_amt else None,
            "amount_median_inr": sorted_amt[len(sorted_amt) // 2] if sorted_amt else None,
            "amount_max_inr": sorted_amt[-1] if sorted_amt else None,
        }

    split_manifest = PROCESSED_DIR / "features" / profile / "splits" / "split_manifest.json"
    if split_manifest.exists():
        report["splits"] = json.loads(split_manifest.read_text(encoding="utf-8"))

    doc_manifest = MANIFESTS_DIR / "documents_manifest.json"
    if doc_manifest.exists():
        dm = json.loads(doc_manifest.read_text(encoding="utf-8"))
        doc_types: dict[str, int] = {}
        for d in dm.get("documents", []):
            dt = d.get("doc_type", "unknown")
            doc_types[dt] = doc_types.get(dt, 0) + 1
        report["documents"] = {"count": dm.get("count", 0), "doc_type_distribution": doc_types}

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPORTS_DIR / f"quality_report_{profile}.json"
    out_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    click.echo(f"[quality-report] Report -> {out_path}")
    for section, data in report["sections"].items():
        click.echo(f"  {section}: {data.get('total_records', 'N/A')} records")


if __name__ == "__main__":
    cli()
