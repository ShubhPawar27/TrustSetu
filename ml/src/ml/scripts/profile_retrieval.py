"""
Stage-by-stage retrieval & backend publication-recheck latency profiler for 1,000 NGOs (10,916 chunks).
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("HF_HUB_OFFLINE", "1")

ML_SRC = Path(__file__).resolve().parents[2]
if str(ML_SRC) not in sys.path:
    sys.path.insert(0, str(ML_SRC))

from ml.retrieval.corpus_builder import build_corpus_and_manifest
from ml.retrieval.embeddings import (
    BM25KeywordRetriever,
    HybridRetriever,
    LocalCosineVectorIndex,
    ONNXEmbeddingEngine,
)
from ml.retrieval.eval_v2 import build_synthetic_public_profiles


def _pct_stats(vals: list[float]) -> dict[str, float]:
    s = sorted(vals)
    n = len(s)
    idx95 = min(n - 1, int(0.95 * n))
    return {
        "p50_ms": round(statistics.median(s), 3),
        "p95_ms": round(s[idx95], 3),
        "max_ms": round(max(s), 3),
    }


def run_profile(label: str) -> dict[str, Any]:
    pub, _ = build_synthetic_public_profiles()
    synth: list[dict[str, Any]] = []
    for i in range(1000):
        t = json.loads(json.dumps(pub[i % len(pub)]))
        t["organization"]["organization_id"] = f"scale-org-{i:04d}"
        t["organization"]["public_name"] = f"{t['organization']['public_name']} Unit {i}"
        t["publication"]["snapshot_id"] = f"scale-snap-{i:04d}"
        synth.append(t)

    t0 = time.perf_counter()
    chunks, _ = build_corpus_and_manifest(synth)
    corpus_ms = (time.perf_counter() - t0) * 1000.0

    bm25 = BM25KeywordRetriever()
    t1 = time.perf_counter()
    bm25.fit(chunks)
    bm25_fit_ms = (time.perf_counter() - t1) * 1000.0

    eng = ONNXEmbeddingEngine("BAAI/bge-small-en-v1.5", local_files_only=True, threads=2)
    sample_vecs = eng.embed_documents([c.text for c in chunks[:64]], batch_size=64)
    full_matrix = np.vstack([sample_vecs] * ((len(chunks) + 63) // 64))[: len(chunks)]

    t_idx = time.perf_counter()
    vec_idx = LocalCosineVectorIndex(384, "BAAI/bge-small-en-v1.5")
    vec_idx.build(chunks, full_matrix)
    vec_build_ms = (time.perf_counter() - t_idx) * 1000.0

    queries = [
        "Golden Community Water total expenditure",
        "Clean Village Water Corridor Pune",
        "FCRA registration status Rural Livelihoods",
        "Primary school libraries Education Maharashtra",
        "Mobile health clinics Rajasthan grant award",
        "Naya Savera Early Grant Trust zero expenditure",
        "Water quality testing training borewell",
        "Solar powered potable water kiosks",
        "Disclosed expenditure categories Gujarat",
        "Public disclosure availability Odisha",
    ] * 2

    # Warmup ONNX query path
    _ = eng.embed_queries(["warmup query"])

    bm25_times: list[float] = []
    embed_times: list[float] = []
    sim_times: list[float] = []
    filter_sim_times: list[float] = []
    rank_times: list[float] = []
    total_times: list[float] = []

    for i, q in enumerate(queries):
        ts = time.perf_counter()
        tb0 = time.perf_counter()
        kw = bm25.search(q, top_k=20)
        tb = (time.perf_counter() - tb0) * 1000.0

        te0 = time.perf_counter()
        qv = eng.embed_queries([q])
        te = (time.perf_counter() - te0) * 1000.0

        tv0 = time.perf_counter()
        de = vec_idx.search(qv, top_k=20)
        tv = (time.perf_counter() - tv0) * 1000.0

        tf0 = time.perf_counter()
        _ = vec_idx.search(qv, top_k=20, organization_id=f"scale-org-{i % 1000:04d}")
        tf = (time.perf_counter() - tf0) * 1000.0

        tr0 = time.perf_counter()
        fused: dict[str, float] = {}
        for rank, c in enumerate(kw, 1):
            fused[c.chunk.chunk_id] = fused.get(c.chunk.chunk_id, 0.0) + 1.0 / (60 + rank)
        for rank, c in enumerate(de, 1):
            fused[c.chunk.chunk_id] = fused.get(c.chunk.chunk_id, 0.0) + 1.0 / (60 + rank)
        _ = sorted(fused.items(), key=lambda x: (-x[1], x[0]))[:8]
        tr = (time.perf_counter() - tr0) * 1000.0
        tot = (time.perf_counter() - ts) * 1000.0

        bm25_times.append(tb)
        embed_times.append(te)
        sim_times.append(tv)
        filter_sim_times.append(tf)
        rank_times.append(tr)
        total_times.append(tot)

    # Also test end-to-end HybridRetriever unfiltered & filtered (n=20)
    hyb = HybridRetriever(bm25, vec_idx, eng)
    hyb_unfiltered: list[float] = []
    hyb_filtered: list[float] = []
    for i, q in enumerate(queries):
        _, tu = hyb.search(q, top_k=8)
        hyb_unfiltered.append(tu["total_ms"])
        _, tf2 = hyb.search(q, top_k=8, organization_id=f"scale-org-{i % 1000:04d}")
        hyb_filtered.append(tf2["total_ms"])

    return {
        "label": label,
        "ngos": 1000,
        "chunks": len(chunks),
        "corpus_build_ms": round(corpus_ms, 2),
        "bm25_fit_ms": round(bm25_fit_ms, 2),
        "vector_index_build_ms": round(vec_build_ms, 2),
        "stages": {
            "bm25_search_unfiltered": _pct_stats(bm25_times),
            "query_embed": _pct_stats(embed_times),
            "vector_sim_unfiltered": _pct_stats(sim_times),
            "vector_sim_org_filtered": _pct_stats(filter_sim_times),
            "rrf_rank": _pct_stats(rank_times),
            "pipeline_sum": _pct_stats(total_times),
        },
        "hybrid_unfiltered": _pct_stats(hyb_unfiltered),
        "hybrid_org_filtered": _pct_stats(hyb_filtered),
    }


if __name__ == "__main__":
    lbl = sys.argv[1] if len(sys.argv) > 1 else "profile"
    print(json.dumps(run_profile(lbl), indent=2))
