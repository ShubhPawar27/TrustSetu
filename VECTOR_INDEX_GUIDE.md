# VECTOR INDEX GUIDE — AskJANVISHWAS

**Module:** [`ml/src/ml/retrieval/embeddings.py`](ml/src/ml/retrieval/embeddings.py) (`LocalCosineVectorIndex`, `BM25KeywordRetriever`, `HybridRetriever`)  
**PostgreSQL Extension Status:** Verified `postgres:16-alpine` (`trustsetu360-db-1`) has `pg_trgm` installed; `pgvector` (`vector`) is **not** available in the container image.

---

## 1. Index Architecture

- **Dense Index (`LocalCosineVectorIndex`):** Stores unit-L2-normalized float32 `(N, 384)` matrix alongside `PublicCorpusChunk` metadata, enforcing pre-filter masks (`organization_id`, `public_state`, `public_sector`) prior to exact `matrix @ q` cosine scoring.
- **Keyword Index (`BM25KeywordRetriever`):** Pure-Python Okapi BM25 (`k1=1.5`, `b=0.75`) over lowercase ASCII + Devanagari Unicode (`\u0900-\u097f`) tokens.
- **Hybrid Fusion (`HybridRetriever`):** Reciprocal Rank Fusion (`rrf_k=60`) merging BM25 and dense cosine rankings.

## 2. Integrity & Incremental Lifecycle Operations

- **Disk Persistence & Checksum Verification:** `LocalCosineVectorIndex.save(dir)` writes `embeddings.npy`, `chunks.json`, and `index_meta.json` recording exact SHA-256 hashes of both files; `load(..., verify_checksums=True)` fails closed on tampering or corruption.
- **Incremental Organization Mutation:** `upsert_organization(org_id, new_chunks, new_embeddings)` and `invalidate_organization(org_id)` cleanly remove stale rows and update the matrix in-process without needing full-corpus downtime.
- **Live Backend Synchronization:** Backend `AskJanvishwasIndexManager` checks `PublicSnapshotCache.generation` and subscribes to `publication_service` hooks (`approve_and_publish_snapshot`, `retract_published_snapshot`) so superseded/retracted snapshots drop out synchronously.
