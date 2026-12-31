"""
CPU ONNX embedding engine, BM25 keyword retriever, local cosine vector index,
and Reciprocal Rank Fusion (RRF) hybrid retriever for Phase 15.4 AskJANVISHWAS.

Uses fastembed + onnxruntime exclusively (zero PyTorch bloat). Explicitly applies
L2 unit normalization to all embedding matrices so raw unnormalized multilingual
ONNX models still yield exact cosine similarity via matrix dot product.
"""
from __future__ import annotations

import hashlib
import heapq
import json
import math
import os
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any, Optional

try:
    import numpy as np
except ImportError:  # pragma: no cover - pure-Python BM25 path works without numpy in API runtime
    np = None  # type: ignore[assignment]

from ml.retrieval.contracts import PublicCorpusChunk, RetrievedChunkCandidate

os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

DEFAULT_MODEL_CACHE_DIR = (
    Path(__file__).resolve().parents[3] / "artifacts" / "askjanvishwas" / "models_cache"
)
DEFAULT_MODEL_MANIFEST = (
    Path(__file__).resolve().parents[3] / "artifacts" / "askjanvishwas" / "model_manifest.json"
)

SUPPORTED_EMBEDDING_MODELS: dict[str, dict[str, Any]] = {
    "BAAI/bge-small-en-v1.5": {
        "dim": 384,
        "query_prefix": "Represent this sentence for searching relevant passages: ",
        "doc_prefix": "",
        "license": "MIT",
    },
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2": {
        "dim": 384,
        "query_prefix": "",
        "doc_prefix": "",
        "license": "Apache-2.0",
    },
}

_TOKEN_RE = re.compile(r"[a-z0-9\u0900-\u097f]+", re.IGNORECASE)

# Standard Hindi/Marathi -> English civic & grant-accounting glossary for cross-lingual BM25 retrieval
_DEVANAGARI_FINANCIAL_GLOSSARY: dict[str, tuple[str, ...]] = {
    # Expenditure
    "खर्च": ("expenditure", "total", "disclosed"),
    "व्यय": ("expenditure", "total", "disclosed"),
    # Funding received
    "प्राप्त": ("received", "funding"),
    "मिळाला": ("received", "funding"),
    "मिळाली": ("received", "funding"),
    "मिळालेला": ("received", "funding"),
    "मिला": ("received", "funding"),
    "निधि": ("funding", "received"),
    "निधी": ("funding", "received"),
    # Grant / award
    "अनुदान": ("grant", "award"),
    "स्वीकृत": ("approved", "award"),
    # Balance / remaining
    "शेष": ("remaining", "balance"),
    "शिल्लक": ("remaining", "balance"),
    "बचा": ("remaining", "balance"),
    # Projects & sectors
    "परियोजना": ("project", "projects"),
    "प्रकल्प": ("project", "projects"),
    "शिक्षा": ("education",),
    "शिक्षण": ("education",),
    "स्वास्थ्य": ("health",),
    "आरोग्य": ("health",),
    "जल": ("water",),
    "पाणी": ("water",),
    # Profile / registration / compliance
    "विवरण": ("summary", "profile", "disclosed"),
    "तपशील": ("summary", "profile", "disclosed"),
    "जानकारी": ("profile", "summary"),
    "माहिती": ("profile", "summary"),
    "पंजीकरण": ("registration", "status"),
    "नोंदणी": ("registration", "status"),
    "संस्था": ("organization", "ngo"),
    "श्रेणी": ("category", "expenditure"),
}


def tokenize_text(text: str) -> list[str]:
    """Tokenize English ASCII and Devanagari (Hindi/Marathi) terms safely."""
    return _TOKEN_RE.findall(text.lower())


def expand_multilingual_query_tokens(tokens: list[str]) -> list[str]:
    """Append canonical English equivalents for known Hindi/Marathi civic/finance tokens."""
    expanded = list(tokens)
    has_received = any(t in ("प्राप्त", "मिळाला", "मिळाली", "मिळालेला", "मिला") for t in tokens)
    for tok in tokens:
        mapped = _DEVANAGARI_FINANCIAL_GLOSSARY.get(tok)
        if mapped:
            # Disambiguate "अनुदान प्राप्त" -> prioritize funding_received over generic award
            if tok == "अनुदान" and has_received:
                expanded.extend(("funding", "received"))
            else:
                expanded.extend(mapped)
    return expanded


def l2_normalize(vectors: np.ndarray) -> np.ndarray:
    """Apply explicit float32 L2 row normalization, handling zero vectors safely."""
    arr = np.asarray(vectors, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    if arr.shape[0] == 0:
        return arr
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms = np.clip(norms, 1e-12, None)
    return (arr / norms).astype(np.float32)


def verify_model_manifest_checksums(manifest_path: Optional[Path] = None) -> dict[str, bool]:
    """Verify locally cached ONNX weights against recorded SHA-256 checksums."""
    target = manifest_path or DEFAULT_MODEL_MANIFEST
    if not target.exists():
        return {}
    payload = json.loads(target.read_text(encoding="utf-8"))
    ml_root = target.resolve().parents[2]
    results: dict[str, bool] = {}
    for item in payload.get("onnx_files", []):
        rel_path = str(item.get("path", ""))
        expected = str(item.get("sha256", ""))
        fpath = ml_root / rel_path
        if not fpath.exists():
            results[rel_path] = False
            continue
        h = hashlib.sha256()
        with fpath.open("rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                h.update(block)
        results[rel_path] = h.hexdigest() == expected
    return results


class ONNXEmbeddingEngine:
    """FastEmbed CPU ONNX embedding wrapper with explicit L2 normalization."""

    def __init__(
        self,
        model_id: str = "BAAI/bge-small-en-v1.5",
        *,
        cache_dir: Optional[Path] = None,
        local_files_only: bool = True,
        threads: int = 2,
    ) -> None:
        if model_id not in SUPPORTED_EMBEDDING_MODELS:
            raise ValueError(
                f"Unsupported embedding model '{model_id}'. Allowed: {sorted(SUPPORTED_EMBEDDING_MODELS)}"
            )
        self.model_id = model_id
        self.spec = SUPPORTED_EMBEDDING_MODELS[model_id]
        self.dim = int(self.spec["dim"])
        self.cache_dir = Path(cache_dir) if cache_dir else DEFAULT_MODEL_CACHE_DIR
        self.local_files_only = local_files_only
        self.threads = threads
        self._embedder: Any = None

    def _ensure_loaded(self) -> Any:
        if self._embedder is None:
            from fastembed import TextEmbedding

            embedder = TextEmbedding(
                model_name=self.model_id,
                cache_dir=str(self.cache_dir),
                threads=self.threads,
                local_files_only=self.local_files_only,
            )
            # Warm ONNX runtime execution graph once during load so first citizen query avoids cold jitter
            _ = list(embedder.embed(["warmup"], batch_size=1))
            self._embedder = embedder
        return self._embedder

    def embed_documents(self, texts: list[str], *, batch_size: int = 32) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        embedder = self._ensure_loaded()
        prefix = self.spec["doc_prefix"]
        prefixed = [f"{prefix}{t}" if prefix else t for t in texts]
        vectors = np.vstack(list(embedder.embed(prefixed, batch_size=batch_size)))
        return l2_normalize(vectors)

    def embed_queries(self, queries: list[str], *, batch_size: int = 16) -> np.ndarray:
        if not queries:
            return np.zeros((0, self.dim), dtype=np.float32)
        embedder = self._ensure_loaded()
        prefix = self.spec["query_prefix"]
        prefixed = [f"{prefix}{q}" if prefix else q for q in queries]
        vectors = np.vstack(list(embedder.embed(prefixed, batch_size=batch_size)))
        return l2_normalize(vectors)


class BM25KeywordRetriever:
    """Pure-Python inverted-index BM25 retriever supporting EN/HI/MR keyword tokens."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self._chunks: list[PublicCorpusChunk] = []
        self._doc_freqs: dict[str, int] = {}
        self._idf: dict[str, float] = {}
        self._postings: dict[str, list[tuple[int, int]]] = {}
        self._doc_lens: list[int] = []
        self._tf: list[Counter[str]] = []
        self._org_docs: dict[str, set[int]] = {}
        self._state_docs: dict[str, set[int]] = {}
        self._sector_docs: dict[str, set[int]] = {}
        self._avgdl: float = 0.0

    def fit(self, chunks: list[PublicCorpusChunk]) -> None:
        self._chunks = list(chunks)
        self._doc_freqs = {}
        self._idf = {}
        self._postings = {}
        self._doc_lens = []
        self._tf = []
        self._org_docs = {}
        self._state_docs = {}
        self._sector_docs = {}
        for idx, ch in enumerate(self._chunks):
            self._org_docs.setdefault(ch.organization_id, set()).add(idx)
            self._state_docs.setdefault(ch.public_state.lower(), set()).add(idx)
            self._sector_docs.setdefault(ch.public_sector.lower(), set()).add(idx)
            searchable = f"{ch.public_name} {ch.public_state} {ch.public_district} {ch.public_sector} {ch.title} {ch.text} {ch.category_label or ''} {ch.reporting_period_start or ''}"
            toks = tokenize_text(searchable)
            counts = Counter(toks)
            self._tf.append(counts)
            self._doc_lens.append(len(toks))
            for term, freq in counts.items():
                self._doc_freqs[term] = self._doc_freqs.get(term, 0) + 1
                self._postings.setdefault(term, []).append((idx, freq))
        n_docs = len(self._chunks)
        self._avgdl = (sum(self._doc_lens) / n_docs) if n_docs else 0.0
        for term, df in self._doc_freqs.items():
            self._idf[term] = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))

    def invalidate_organization(self, organization_id: str) -> None:
        kept = [c for c in self._chunks if c.organization_id != organization_id]
        self.fit(kept)

    def upsert_organization(self, organization_id: str, new_chunks: list[PublicCorpusChunk]) -> None:
        kept = [c for c in self._chunks if c.organization_id != organization_id]
        kept.extend(new_chunks)
        self.fit(kept)

    def _allowed_doc_set(
        self,
        *,
        organization_id: Optional[str],
        state: Optional[str],
        sector: Optional[str],
    ) -> Optional[set[int]]:
        allowed: Optional[set[int]] = None
        if organization_id is not None:
            allowed = set(self._org_docs.get(organization_id, ()))
        if state is not None:
            st_set = self._state_docs.get(state.lower(), set())
            allowed = set(st_set) if allowed is None else (allowed & st_set)
        if sector is not None:
            sec_set = self._sector_docs.get(sector.lower(), set())
            allowed = set(sec_set) if allowed is None else (allowed & sec_set)
        return allowed

    def search(
        self,
        query: str,
        *,
        top_k: int = 10,
        organization_id: Optional[str] = None,
        state: Optional[str] = None,
        sector: Optional[str] = None,
    ) -> list[RetrievedChunkCandidate]:
        if not self._chunks:
            return []
        q_terms = expand_multilingual_query_tokens(tokenize_text(query))
        if not q_terms:
            return []
        avgdl = self._avgdl or 1.0
        allowed = self._allowed_doc_set(
            organization_id=organization_id, state=state, sector=sector
        )
        if allowed is not None and not allowed:
            return []

        scores_by_idx: dict[int, float] = {}
        k1 = self.k1
        b = self.b

        # Fast path for small filtered set (e.g., pinned single organization ~11 chunks)
        if allowed is not None and len(allowed) <= 128:
            for idx in allowed:
                tf_map = self._tf[idx]
                dl_norm = (1.0 - b) + b * ((self._doc_lens[idx] or 1) / avgdl)
                sc = 0.0
                for term in q_terms:
                    freq = tf_map.get(term, 0)
                    if freq > 0:
                        sc += self._idf[term] * ((freq * (k1 + 1.0)) / (freq + k1 * dl_norm))
                if sc > 0.0:
                    scores_by_idx[idx] = sc
        else:
            # Inverted posting list traversal avoids O(N) scan over unrelated chunks
            for term in q_terms:
                postings = self._postings.get(term)
                if not postings:
                    continue
                idf = self._idf[term]
                for idx, freq in postings:
                    if allowed is not None and idx not in allowed:
                        continue
                    dl_norm = (1.0 - b) + b * ((self._doc_lens[idx] or 1) / avgdl)
                    scores_by_idx[idx] = scores_by_idx.get(idx, 0.0) + idf * (
                        (freq * (k1 + 1.0)) / (freq + k1 * dl_norm)
                    )

        if not scores_by_idx:
            return []
        top_pairs = heapq.nlargest(
            top_k,
            scores_by_idx.items(),
            key=lambda kv: (kv[1], self._chunks[kv[0]].chunk_id),
        )
        # Re-sort ties consistently descending by score, ascending by chunk_id
        top_pairs.sort(key=lambda kv: (-kv[1], self._chunks[kv[0]].chunk_id))
        return [
            RetrievedChunkCandidate(
                chunk=self._chunks[idx],
                score=round(sc, 6),
                retrieval_method="keyword_bm25",
            )
            for idx, sc in top_pairs
        ]


class LocalCosineVectorIndex:
    """
    Exact float32 L2-normalized cosine similarity index with precomputed metadata
    lookup tables, zero-copy unfiltered matrix scan, argpartition top-K, and
    incremental organization-level invalidation/replacement.
    """

    def __init__(self, embedding_dim: int = 384, model_id: str = "BAAI/bge-small-en-v1.5") -> None:
        if np is None:
            raise RuntimeError("numpy is required for LocalCosineVectorIndex dense vector search.")
        self.embedding_dim = embedding_dim
        self.model_id = model_id
        self._chunks: list[PublicCorpusChunk] = []
        self._matrix: np.ndarray = np.zeros((0, embedding_dim), dtype=np.float32)
        self._org_indices: dict[str, np.ndarray] = {}
        self._state_indices: dict[str, np.ndarray] = {}
        self._sector_indices: dict[str, np.ndarray] = {}

    def _rebuild_filter_maps(self) -> None:
        org_lists: dict[str, list[int]] = {}
        state_lists: dict[str, list[int]] = {}
        sector_lists: dict[str, list[int]] = {}
        for i, ch in enumerate(self._chunks):
            org_lists.setdefault(ch.organization_id, []).append(i)
            state_lists.setdefault(ch.public_state.lower(), []).append(i)
            sector_lists.setdefault(ch.public_sector.lower(), []).append(i)
        self._org_indices = {k: np.asarray(v, dtype=np.int64) for k, v in org_lists.items()}
        self._state_indices = {k: np.asarray(v, dtype=np.int64) for k, v in state_lists.items()}
        self._sector_indices = {k: np.asarray(v, dtype=np.int64) for k, v in sector_lists.items()}

    @property
    def size(self) -> int:
        return len(self._chunks)

    @property
    def chunks(self) -> list[PublicCorpusChunk]:
        return list(self._chunks)

    def build(self, chunks: list[PublicCorpusChunk], embeddings: np.ndarray) -> None:
        normed = np.ascontiguousarray(l2_normalize(embeddings), dtype=np.float32)
        if len(chunks) != normed.shape[0]:
            raise ValueError("Chunk count does not match embedding rows")
        self._chunks = list(chunks)
        self._matrix = normed
        self._rebuild_filter_maps()
        if normed.shape[0] > 0:
            _ = normed[: min(64, normed.shape[0])] @ np.zeros(self.embedding_dim, dtype=np.float32)

    def invalidate_organization(self, organization_id: str) -> int:
        if organization_id not in self._org_indices:
            return 0
        keep_indices = [i for i, c in enumerate(self._chunks) if c.organization_id != organization_id]
        removed = len(self._chunks) - len(keep_indices)
        self._chunks = [self._chunks[i] for i in keep_indices]
        if keep_indices:
            self._matrix = np.ascontiguousarray(self._matrix[keep_indices], dtype=np.float32)
        else:
            self._matrix = np.zeros((0, self.embedding_dim), dtype=np.float32)
        self._rebuild_filter_maps()
        return removed

    def upsert_organization(
        self,
        organization_id: str,
        new_chunks: list[PublicCorpusChunk],
        new_embeddings: np.ndarray,
    ) -> None:
        self.invalidate_organization(organization_id)
        if not new_chunks:
            return
        normed = l2_normalize(new_embeddings)
        if len(new_chunks) != normed.shape[0]:
            raise ValueError("New chunk count does not match new embedding rows")
        self._chunks.extend(new_chunks)
        if self._matrix.shape[0] == 0:
            self._matrix = np.ascontiguousarray(normed, dtype=np.float32)
        else:
            self._matrix = np.ascontiguousarray(
                np.vstack([self._matrix, normed]), dtype=np.float32
            )
        self._rebuild_filter_maps()

    def _filtered_indices(
        self,
        *,
        organization_id: Optional[str],
        state: Optional[str],
        sector: Optional[str],
    ) -> Optional[np.ndarray]:
        if organization_id is None and state is None and sector is None:
            return None
        candidate: Optional[np.ndarray] = None
        if organization_id is not None:
            candidate = self._org_indices.get(organization_id, np.empty(0, dtype=np.int64))
        if state is not None:
            st_arr = self._state_indices.get(state.lower(), np.empty(0, dtype=np.int64))
            candidate = st_arr if candidate is None else np.intersect1d(candidate, st_arr, assume_unique=True)
        if sector is not None:
            sec_arr = self._sector_indices.get(sector.lower(), np.empty(0, dtype=np.int64))
            candidate = sec_arr if candidate is None else np.intersect1d(candidate, sec_arr, assume_unique=True)
        return candidate

    def search(
        self,
        query_vector: np.ndarray,
        *,
        top_k: int = 10,
        organization_id: Optional[str] = None,
        state: Optional[str] = None,
        sector: Optional[str] = None,
    ) -> list[RetrievedChunkCandidate]:
        if len(self._chunks) == 0 or top_k <= 0:
            return []
        q = l2_normalize(query_vector)[0]
        cand_indices = self._filtered_indices(
            organization_id=organization_id, state=state, sector=sector
        )

        if cand_indices is None:
            # Zero-copy BLAS matrix-vector cosine similarity over contiguous index
            sims = self._matrix @ q
            n = len(sims)
            if n > top_k:
                part = np.argpartition(-sims, top_k - 1)[:top_k]
                order = part[np.argsort(-sims[part])]
            else:
                order = np.argsort(-sims)
            return [
                RetrievedChunkCandidate(
                    chunk=self._chunks[int(pos)],
                    score=round(float(sims[pos]), 6),
                    retrieval_method="semantic_onnx",
                )
                for pos in order
            ]

        if len(cand_indices) == 0:
            return []
        sims = self._matrix[cand_indices] @ q
        n = len(sims)
        if n > top_k:
            part = np.argpartition(-sims, top_k - 1)[:top_k]
            order = part[np.argsort(-sims[part])]
        else:
            order = np.argsort(-sims)
        return [
            RetrievedChunkCandidate(
                chunk=self._chunks[int(cand_indices[pos])],
                score=round(float(sims[pos]), 6),
                retrieval_method="semantic_onnx",
            )
            for pos in order
        ]

    def save(self, target_dir: Path) -> dict[str, Any]:
        target_dir.mkdir(parents=True, exist_ok=True)
        matrix_path = target_dir / "embeddings.npy"
        chunks_path = target_dir / "chunks.json"
        meta_path = target_dir / "index_meta.json"

        np.save(matrix_path, self._matrix)
        chunks_text = json.dumps([c.model_dump() for c in self._chunks], indent=2) + "\n"
        chunks_path.write_text(chunks_text, encoding="utf-8")

        meta = {
            "model_id": self.model_id,
            "embedding_dim": self.embedding_dim,
            "chunk_count": len(self._chunks),
            "chunks_sha256": hashlib.sha256(chunks_text.encode("utf-8")).hexdigest(),
            "matrix_sha256": hashlib.sha256(matrix_path.read_bytes()).hexdigest(),
        }
        meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        return meta

    @classmethod
    def load(cls, target_dir: Path, *, verify_checksums: bool = True) -> "LocalCosineVectorIndex":
        meta_path = target_dir / "index_meta.json"
        chunks_path = target_dir / "chunks.json"
        matrix_path = target_dir / "embeddings.npy"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        chunks_text = chunks_path.read_text(encoding="utf-8")
        if verify_checksums:
            if hashlib.sha256(chunks_text.encode("utf-8")).hexdigest() != meta["chunks_sha256"]:
                raise ValueError("Vector index chunks.json SHA-256 mismatch")
            if hashlib.sha256(matrix_path.read_bytes()).hexdigest() != meta["matrix_sha256"]:
                raise ValueError("Vector index embeddings.npy SHA-256 mismatch")
        chunks = [PublicCorpusChunk.model_validate(item) for item in json.loads(chunks_text)]
        matrix = np.load(matrix_path)
        inst = cls(embedding_dim=int(meta["embedding_dim"]), model_id=str(meta["model_id"]))
        inst.build(chunks, matrix)
        return inst


class HybridRetriever:
    """Reciprocal Rank Fusion (RRF) combining BM25 keyword search + ONNX dense vector similarity."""

    def __init__(
        self,
        bm25: BM25KeywordRetriever,
        vector_index: Optional[LocalCosineVectorIndex] = None,
        embedding_engine: Optional[ONNXEmbeddingEngine] = None,
        *,
        rrf_k: int = 60,
        bm25_weight: float = 1.0,
        dense_weight: float = 1.0,
    ) -> None:
        self.bm25 = bm25
        self.vector_index = vector_index
        self.embedding_engine = embedding_engine
        self.rrf_k = rrf_k
        self.bm25_weight = bm25_weight
        self.dense_weight = dense_weight

    def search(
        self,
        query: str,
        *,
        top_k: int = 8,
        organization_id: Optional[str] = None,
        state: Optional[str] = None,
        sector: Optional[str] = None,
        candidate_pool: int = 20,
    ) -> tuple[list[RetrievedChunkCandidate], dict[str, float]]:
        t0 = time.perf_counter()
        kw_hits = self.bm25.search(
            query,
            top_k=candidate_pool,
            organization_id=organization_id,
            state=state,
            sector=sector,
        )
        t_kw = (time.perf_counter() - t0) * 1000.0

        dense_hits: list[RetrievedChunkCandidate] = []
        t_dense = 0.0
        if self.vector_index is not None and self.embedding_engine is not None and self.vector_index.size > 0:
            td0 = time.perf_counter()
            q_vec = self.embedding_engine.embed_queries([query])
            dense_hits = self.vector_index.search(
                q_vec,
                top_k=candidate_pool,
                organization_id=organization_id,
                state=state,
                sector=sector,
            )
            t_dense = (time.perf_counter() - td0) * 1000.0

        fused_scores: dict[str, float] = {}
        chunk_by_id: dict[str, PublicCorpusChunk] = {}

        for rank, cand in enumerate(kw_hits, start=1):
            cid = cand.chunk.chunk_id
            chunk_by_id[cid] = cand.chunk
            fused_scores[cid] = fused_scores.get(cid, 0.0) + self.bm25_weight / (self.rrf_k + rank)

        for rank, cand in enumerate(dense_hits, start=1):
            cid = cand.chunk.chunk_id
            chunk_by_id[cid] = cand.chunk
            fused_scores[cid] = fused_scores.get(cid, 0.0) + self.dense_weight / (self.rrf_k + rank)

        ordered = sorted(fused_scores.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
        results = [
            RetrievedChunkCandidate(
                chunk=chunk_by_id[cid],
                score=round(score, 6),
                retrieval_method="hybrid_rrf" if dense_hits else "keyword_bm25",
            )
            for cid, score in ordered
        ]
        timings = {
            "bm25_ms": round(t_kw, 3),
            "dense_ms": round(t_dense, 3),
            "total_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        }
        return results, timings
