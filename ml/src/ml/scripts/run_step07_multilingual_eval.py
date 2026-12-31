"""Step 07 Reproducible AskJANVISHWAS Multilingual Evaluation (EN/HI/MR + BM25 Glossary + MiniLM ONNX)."""
from __future__ import annotations

import json
import math
import statistics
import sys
import time
from pathlib import Path

ML_SRC = Path(__file__).resolve().parents[2]
ML_ROOT = ML_SRC.parent
if str(ML_SRC) not in sys.path:
    sys.path.insert(0, str(ML_SRC))

from ml.retrieval.answer_engine import AskJanvishwasEngine
from ml.retrieval.corpus_builder import build_corpus_and_manifest
from ml.retrieval.embeddings import BM25KeywordRetriever, ONNXEmbeddingEngine, LocalCosineVectorIndex
from ml.retrieval.eval_v2 import build_eval_v2_cases, build_synthetic_public_profiles


def _score_list(rel: set[str], ret: list[str]) -> tuple[float, float, float, float]:
    r1 = 1.0 if (ret and ret[0] in rel) else 0.0
    r5 = 1.0 if any(x in rel for x in ret) else 0.0
    mrr = 0.0
    ndcg = 0.0
    for i, x in enumerate(ret, start=1):
        if x in rel:
            mrr = 1.0 / i
            ndcg = 1.0 / math.log2(i + 1)
            break
    return r1, r5, mrr, ndcg


def main() -> None:
    out_dir = ML_ROOT / "reports" / "askjanvishwas_step07"
    out_dir.mkdir(parents=True, exist_ok=True)
    pub, nonpub = build_synthetic_public_profiles()
    cases = build_eval_v2_cases(pub, nonpub)
    eng = AskJanvishwasEngine(pub)

    by_lang: dict[str, list[tuple[float, float, float, float, float]]] = {"en": [], "hi": [], "mr": []}
    for c in cases:
        if not c["relevant_chunk_types"] or not c["expected_org_id"]:
            continue
        t0 = time.perf_counter()
        resp = eng.answer_question(c["query"])
        lat = (time.perf_counter() - t0) * 1000.0
        rel = {f"{c['expected_org_id']}:{ct}" for ct in c["relevant_chunk_types"]}
        ret = [f"{cit.organization_id}:{cit.chunk_type}" for cit in resp.citations[:5]]
        r1, r5, mrr, ndcg = _score_list(rel, ret)
        by_lang[c["language"]].append((r1, r5, mrr, ndcg, lat))

    summary_e2e: dict[str, dict[str, float | int]] = {}
    for lg, vals in by_lang.items():
        n = len(vals)
        summary_e2e[lg] = {
            "n": n,
            "recall_at_1": round(sum(v[0] for v in vals) / n, 4),
            "recall_at_5": round(sum(v[1] for v in vals) / n, 4),
            "mrr": round(sum(v[2] for v in vals) / n, 4),
            "ndcg_at_5": round(sum(v[3] for v in vals) / n, 4),
            "p50_ms": round(statistics.median(v[4] for v in vals), 2),
        }

    # Also test raw BM25 (with Devanagari->English glossary expansion) on the 22 cross-lingual probes
    chunks, _ = build_corpus_and_manifest(pub, embedding_model_id="BAAI/bge-small-en-v1.5", embedding_dim=384)
    bm25 = BM25KeywordRetriever()
    bm25.fit(chunks)
    multi = ONNXEmbeddingEngine(
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        local_files_only=True,
        threads=2,
    )
    vecs = multi.embed_documents([ch.text for ch in chunks], batch_size=32)
    vidx = LocalCosineVectorIndex(embedding_dim=384, model_id=multi.model_id)
    vidx.build(chunks, vecs)

    probe_hi_mr = [
        ("hi", "ग्रामीण सेवा फाउंडेशन शिक्षा व्यय", "11111111-1111-4111-8111-111111111102"),
        ("hi", "गोल्डन कम्युनिटी वाटर कुल खर्च और अनुदान", "11111111-1111-4111-8111-111111111101"),
        ("hi", "Golden Community Water का कुल खर्च कितना है?", "11111111-1111-4111-8111-111111111101"),
        ("mr", "Golden Community Water चा एकूण खर्च किती आहे?", "11111111-1111-4111-8111-111111111101"),
        ("mr", "Golden Community Water ला एकूण किती निधी मिळाला?", "11111111-1111-4111-8111-111111111101"),
        ("mixed", "Gramin Seva Foundation Pune खर्च education", "11111111-1111-4111-8111-111111111102"),
    ]
    probe_out = []
    for lg, q, expected_org in probe_hi_mr:
        t0 = time.perf_counter()
        bhits = bm25.search(q, top_k=5)
        bm25_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        t1 = time.perf_counter()
        dhits = vidx.search(multi.embed_queries([q]), top_k=5)
        dense_ms = round((time.perf_counter() - t1) * 1000.0, 2)
        probe_out.append({
            "lang": lg,
            "query": q,
            "expected_org": expected_org,
            "bm25_glossary_top1_ok": bool(bhits and bhits[0].chunk.organization_id == expected_org),
            "bm25_ms": bm25_ms,
            "minilm_dense_top1_ok": bool(dhits and dhits[0].chunk.organization_id == expected_org),
            "minilm_ms": dense_ms,
        })

    payload = {"e2e_corrected_labels": summary_e2e, "cross_lingual_probes": probe_out}
    out_file = out_dir / "multilingual_step07_summary.json"
    out_file.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
