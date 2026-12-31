"""
ml/scripts/proofextract_cli.py — Phase 15.2 ProofExtract CLI Entrypoint

Subcommands:
  write-artifact-manifest   Write & verify OCR ONNX model SHA-256 manifest
  expand-dataset            Generate Golden Synthetic Invoice + 500-doc v2 suite
  extract-file              Run full ProofExtract pipeline on a single document
  verify-golden             Verify Step 30 Golden Synthetic Invoice (native + scanned + PNG)
  run-benchmark             Execute Experiments A–E on unseen test templates
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import click

ML_ROOT = Path(__file__).resolve().parent.parent.parent.parent  # d:\Projects\TrustSetu360\ml\


def _ensure_paths() -> None:
    src = str(ML_ROOT / "src")
    if src not in sys.path:
        sys.path.insert(0, src)


@click.group()
def cli() -> None:
    """ProofExtract Document Intelligence CLI (Phase 15.2)."""


@cli.command("write-artifact-manifest")
def write_artifact_manifest_cmd() -> None:
    """Inspect OCR ONNX model artifacts and write checksummed manifest."""
    _ensure_paths()
    from ml.document_ai.ocr_engine import write_model_artifact_manifest

    out = ML_ROOT / "artifacts" / "proofextract" / "model_manifest.json"
    p = write_model_artifact_manifest(out)
    data = json.loads(p.read_text(encoding="utf-8"))
    click.echo(f"[artifact-manifest] {data['engine_name']} {data['engine_version']} -> {p}")
    for mf in data["model_files"]:
        click.echo(f"  {mf['filename']}: {mf['size_bytes']}B sha256={mf['sha256'][:16]}...")


@cli.command("expand-dataset")
@click.option("--count", default=500, type=int)
def expand_dataset_cmd(count: int) -> None:
    """Generate Step 30 Golden Invoice + expanded multi-format synthetic dataset."""
    _ensure_paths()
    from ml.document_ai.dataset_expander import (
        generate_expanded_proofextract_dataset,
        generate_golden_invoice_suite,
    )

    t0 = time.time()
    golden = generate_golden_invoice_suite(ML_ROOT / "datasets" / "golden")
    click.echo(f"[golden-invoice] Generated SYN-INV-2026-001 (native PDF, scanned PDF, PNG)")
    for k, meta in golden["files"].items():
        click.echo(f"  {k}: sha256={meta['sha256'][:16]}... ({meta['size_bytes']}B)")

    manifest = generate_expanded_proofextract_dataset(
        ML_ROOT / "datasets" / "proofextract_v2", total_docs=count
    )
    click.echo(
        f"[expand-dataset] {manifest['total_docs']} docs "
        f"(dev={manifest['dev_docs']}, test={manifest['test_docs']}) "
        f"in {time.time() - t0:.2f}s"
    )


@cli.command("extract-file")
@click.argument("file_path")
@click.option("--profile", default="contrast_deskew", type=click.Choice(["raw", "light_normalize", "contrast_deskew", "binarize_clean"]))
@click.option("--output-json", default=None)
def extract_file_cmd(file_path: str, profile: str, output_json: str | None) -> None:
    """Run full ProofExtract pipeline on a single document."""
    _ensure_paths()
    from ml.document_ai.pipeline import ProofExtractPipeline

    p = Path(file_path)
    pipe = ProofExtractPipeline(preprocess_profile=profile)  # type: ignore[arg-type]
    res = pipe.process_file(p)
    payload = res.model_dump_json(indent=2)
    if output_json:
        Path(output_json).write_text(payload, encoding="utf-8")
    else:
        click.echo(payload)
    sys.exit(0 if res.status in ("suggested", "needs_manual_review") else 1)


@cli.command("verify-golden")
def verify_golden_cmd() -> None:
    """Run Step 30 Golden Synthetic Invoice verification across native, scanned PDF, and PNG."""
    _ensure_paths()
    from ml.document_ai.pipeline import ProofExtractPipeline

    ann_path = ML_ROOT / "datasets" / "golden" / "golden_invoice_annotation.json"
    if not ann_path.exists():
        click.echo("[verify-golden] FAIL: golden annotation missing; run expand-dataset first", err=True)
        sys.exit(1)

    ann = json.loads(ann_path.read_text(encoding="utf-8"))
    pipe = ProofExtractPipeline(preprocess_profile="contrast_deskew")
    all_ok = True
    results_summary = {}

    for variant, info in ann["files"].items():
        res = pipe.process_file(
            Path(info["path"]),
            document_id=f"golden-{variant}",
            document_version_id=f"golden-{variant}-v1",
            expected_sha256=info["sha256"],
        )
        by_name = {f.field_name: f.normalized_value for f in res.fields}
        matches = {
            "invoice_number": by_name.get("invoice_number") == ann["invoice_number"],
            "invoice_date": by_name.get("invoice_date") == ann["invoice_date"],
            "vendor_name": (by_name.get("vendor_name") or "").lower() == ann["vendor_name"].lower(),
            "currency": by_name.get("currency") == ann["currency"],
            "total_amount": by_name.get("total_amount") == ann["total_amount"],
        }
        core_financial_ok = (
            matches["invoice_number"]
            and matches["invoice_date"]
            and matches["currency"]
            and matches["total_amount"]
            and res.committed is False
        )
        all_ok = all_ok and core_financial_ok
        results_summary[variant] = {
            "status": res.status,
            "committed": res.committed,
            "duration_ms": res.total_duration_ms,
            "extracted": {k: by_name.get(k) for k in matches},
            "exact_matches": matches,
            "core_financial_ok": core_financial_ok,
        }
        click.echo(
            f"[verify-golden] {variant}: core_ok={core_financial_ok} all_exact={all(matches.values())} "
            f"status={res.status} duration={res.total_duration_ms}ms matches={matches}"
        )

    out_path = ML_ROOT / "reports" / "proofextract" / "golden_verification.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results_summary, indent=2), encoding="utf-8")
    sys.exit(0 if all_ok else 1)


@cli.command("run-benchmark")
@click.option("--max-per-slice", default=30, type=int)
def run_benchmark_cmd(max_per_slice: int) -> None:
    """Run Experiments A-E on unseen test templates."""
    _ensure_paths()
    from ml.document_ai.benchmark import run_benchmark_suite

    ann_path = ML_ROOT / "datasets" / "proofextract_v2" / "annotations_v2.json"
    rep_dir = ML_ROOT / "reports" / "proofextract"
    summary = run_benchmark_suite(ann_path, rep_dir, max_per_slice=max_per_slice)

    for exp_name, metrics in summary["experiments"].items():
        click.echo(
            f"[{exp_name}] n={metrics.get('sample_count')} "
            f"inv_em={metrics.get('invoice_number_em')} "
            f"date_nm={metrics.get('invoice_date_nm')} "
            f"vendor_f1={metrics.get('vendor_name_token_f1')} "
            f"amt_em={metrics.get('total_amount_em')} "
            f"f1={metrics.get('field_f1')} "
            f"doc_em={metrics.get('document_exact_match')} "
            f"abstain={metrics.get('abstention_rate')} "
            f"p50={metrics.get('p50_latency_ms')}ms p95={metrics.get('p95_latency_ms')}ms"
        )


if __name__ == "__main__":
    cli()
