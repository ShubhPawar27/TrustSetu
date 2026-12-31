"""
ml/document_ai/worker.py — Isolated Subprocess Extraction Worker (Step 28)

Executes ProofExtractPipeline inside a separate OS subprocess with a stripped
environment (zero DB/MinIO/session secrets, zero network client configuration),
reading an immutable local temp file path via CLI args and emitting JSON to stdout.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ml.document_ai.pipeline import ProofExtractPipeline


def main() -> int:
    parser = argparse.ArgumentParser(description="Isolated ProofExtract document worker")
    parser.add_argument("--file-path", required=True)
    parser.add_argument("--filename", required=True)
    parser.add_argument("--document-id", required=True)
    parser.add_argument("--version-id", required=True)
    parser.add_argument("--expected-sha256", default=None)
    parser.add_argument("--preprocess-profile", default="contrast_deskew")
    parser.add_argument("--timeout-seconds", type=float, default=30.0)
    args = parser.parse_args()

    path = Path(args.file_path).resolve()
    data = path.read_bytes()
    pipe = ProofExtractPipeline(
        preprocess_profile=args.preprocess_profile,
        ocr_timeout_seconds=args.timeout_seconds,
    )
    res = pipe.process_bytes(
        data=data,
        filename=args.filename,
        document_id=args.document_id,
        document_version_id=args.version_id,
        expected_sha256=args.expected_sha256,
    )
    sys.stdout.write(res.model_dump_json())
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
