"""
CLI runner for Phase 15.3 ExplainMyAlert evaluation and Golden scenario check.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from ml.explanation.eval_v2 import run_explainmyalert_evaluation


def main() -> int:
    parser = argparse.ArgumentParser(description="TrustSetu360 ExplainMyAlert CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("evaluate", help="Build V2 evaluation dataset and run Experiment A + Experiment C")
    args = parser.parse_args()

    ml_root = Path(__file__).resolve().parents[3]
    if args.cmd == "evaluate":
        res = run_explainmyalert_evaluation(
            datasets_dir=ml_root / "datasets" / "evaluation",
            reports_dir=ml_root / "reports" / "explainmyalert",
        )
        print(json.dumps(res["experiment_a_deterministic"], indent=2))
        print(json.dumps(res["experiment_c_grounding_validator_and_fallback"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
