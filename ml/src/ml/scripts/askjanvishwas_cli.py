"""
CLI runner for Phase 15.4 AskJANVISHWAS evaluation, embedding benchmarks, and corpus export.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ML_SRC = Path(__file__).resolve().parents[2]
if str(ML_SRC) not in sys.path:
    sys.path.insert(0, str(ML_SRC))

from ml.retrieval.eval_v2 import run_all_evaluations


def main() -> None:
    ml_root = Path(__file__).resolve().parents[3]
    report = run_all_evaluations(
        output_dir=ml_root / "reports" / "askjanvishwas",
        dataset_out=ml_root / "datasets" / "evaluation" / "askjanvishwas_v2.json",
    )
    summary = {
        "case_count": report["dataset_summary"]["case_count"],
        "chunk_count": report["corpus_manifest"]["chunk_count"],
        "exp_a_status_acc": report["experiments"]["experiment_a_bm25_structured"]["status_accuracy"],
        "exp_a_intent_acc": report["experiments"]["experiment_a_bm25_structured"]["intent_accuracy"],
        "exp_c_status_acc": report["experiments"]["experiment_c_hybrid_rrf"]["status_accuracy"],
        "exp_c_intent_acc": report["experiments"]["experiment_c_hybrid_rrf"]["intent_accuracy"],
        "exp_c_retraction_acc": report["experiments"]["experiment_c_hybrid_rrf"]["retraction_metrics"]["retraction_accuracy"],
        "exp_d_passed": report["experiments"]["experiment_d_lifecycle_invalidation"]["lifecycle_passed"],
        "exp_e_status": report["experiments"]["experiment_e_live_llm_rag"]["status"],
        "exp_f_passed": report["experiments"]["experiment_f_grounding_validator_and_race_defense"]["all_checks_passed"],
        "scale_100": report["scale_benchmark"]["ngo_100"],
        "scale_1000": report["scale_benchmark"]["ngo_1000"],
        "embeddings": report["embedding_model_comparison"],
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
