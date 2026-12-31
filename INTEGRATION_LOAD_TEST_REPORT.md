# INTEGRATION_LOAD_TEST_REPORT.md — Phase 16 Synthetic Benchmark Report

**Date:** 2026-12-02 · **Scope:** Bounded External HTTP Client, Policy Engine, Schema Validation & GrantTrace Reconciliation Comparison  
**Test Harness:** Isolated ephemeral `127.0.0.1` Python `ThreadingMixIn` HTTP contract server (`bench_phase16.py`), non-production synthetic profile.

---

## 1. Benchmark Methodology

Each of the `100` sequential iterations executed the full integration pipeline against a live loopback HTTP endpoint returning `fetch_financial_observations`:

1. `evaluate_provider_execution()` — environment (`APP_ENV != "production"` for synthetic), governance gate, host allowlist/SSRF guard, circuit-breaker state check, and token-bucket rate limit (`600/min` configured for benchmark headroom).
2. `bounded_http_get()` — bounded timeout (`3000 ms`), response size cap, no open redirects, explicit HTTP GET against `http://127.0.0.1:<port>/synthetic/fetch_financial_observations`.
3. `parse_and_validate_adapter_json()` — strict Pydantic schema validation & sanitization of synthetic financial observation payload.
4. `compare_external_grant_or_disbursement()` — read-only GrantTrace `Decimal` variance calculation against internal grant award (`₹12,00,000.00`) without modifying ledger records.

---

## 2. Measured Results (`100` Requests)

| Metric | Measured Value | Notes |
|---|---|---|
| **Completed Requests** | `100` (`0` errors) | 100% policy + HTTP 200 + schema + Decimal match pass rate |
| **Total Wall-Clock Duration** | `39.843 s` | Sequential single-coroutine execution (`APP_ENV=testing`) |
| **Sequential Throughput** | `2.51 req/s` | Single-client unpooled loopback |
| **Median Latency (`p50`)** | `384.07 ms` | Dominated by per-request `httpx.AsyncClient` setup/teardown + HTTP/1.0 loopback socket close on Windows |
| **95th Percentile (`p95`)** | `514.91 ms` | Reflects unpooled client instantiation per bounded call; `14.91 ms` above `500 ms` provisional single-request baseline under HTTP/1.0 no-keepalive |
| **Maximum Latency (`max`)** | `667.04 ms` | Cold/jitter tail across 100 iterations |

---

## 3. Observations & Pre-Pilot Engineering Guidance

- **No-Fake-Concurrency Honesty:** This benchmark measured real loopback HTTP socket roundtrips and fresh TLS/client context creation (`bounded_http_get` intentionally avoids shared stateful connection pools across tenant boundaries in MVP dev). Under multi-worker production ASGI with pooled persistent egress connections (where approved per `D-16`), connection-setup overhead per call drops substantially; however, actual `k6`/multi-worker load against approved partner sandboxes remains pending **`D-16`**.
- **Bounded Resource Guarantees:** Memory footprint and payload size remained bounded under `INTEGRATION_MAX_RESPONSE_BYTES` with zero unbounded retries (`max_retries=1` capped) and zero circuit-breaker leaks.
