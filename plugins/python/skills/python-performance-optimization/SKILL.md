---
name: python-performance-optimization
description: Profile and optimize slow Python code - cProfile, py-spy, line_profiler, tracemalloc, benchmarking, caching, data structures, vectorization, concurrency model choice, database batching and memory leaks. Use when debugging slow Python code, reducing latency or memory, finding bottlenecks or leaks, or deciding between asyncio, threads and processes.
metadata:
  scope: optimization
  version: "2.0.0"
---

# Python Performance Optimization

Measure first, change one thing, measure again. Do not apply micro-optimizations without a profile that points at the code.

## When to load which reference

| Need | Load |
|------|------|
| Choosing/using a profiler, finding a memory leak, benchmarking (timeit, pytest-benchmark) | `references/profiling.md` |
| What to change once the hotspot is known: data structures, caching, NumPy, concurrency model, DB batching, slots | `references/optimization-patterns.md` |

## Workflow

1. **Define the target**: latency p95, throughput, memory ceiling, startup time. No target, no optimization.
2. **Reproduce** with a realistic, repeatable workload; capture a baseline number.
3. **Profile**: CPU -> cProfile/py-spy; memory -> tracemalloc; I/O wait -> check whether time is in the DB/network (tracing, `EXPLAIN ANALYZE`) rather than Python.
4. **Fix the biggest cost** in this order: algorithm / data structure -> avoid work (cache, batch, skip) -> concurrency model -> vectorize/native -> micro-optimizations.
5. **Re-measure** against the baseline; keep the change only if it is a clear win; add a benchmark or test guarding it.
6. Record the before/after in the PR.

## Decision guide

| Symptom | First suspect |
|---------|---------------|
| CPU high, pure-Python loops | Algorithmic complexity, wrong data structure, vectorizable |
| CPU low, latency high | Waiting on I/O: sequential calls to parallelize, N+1 queries, missing index |
| Memory grows over time | Unbounded cache/collection, leaked references (tracemalloc snapshots) |
| Memory spike on load | Loading whole file/result into a list: stream with generators/chunks |
| Slow startup | Heavy imports (`-X importtime`), eager initialization |
| Many small objects | `slots=True` dataclasses, tuples/arrays instead of dicts |

## Gotchas

- Profilers distort: cProfile overhead inflates small-function cost; confirm with py-spy or timing.
- Threads do not speed up CPU-bound Python (GIL); processes cost pickling/IPC.
- `lru_cache` without `maxsize` on unbounded keys is a memory leak; on methods it pins `self`.
- Benchmarks on tiny inputs mislead: use production-sized data and compare distributions, not one run.
- Async only helps if every call in the path is non-blocking; one blocking call stalls the loop.
- Premature optimization hurts readability: keep the clear version unless the gain is measured and material.

## Checklist

- [ ] Target and baseline recorded
- [ ] Bottleneck identified with a profiler
- [ ] Complexity/data structure and I/O pattern reviewed before micro-tuning
- [ ] Caches bounded and invalidation considered
- [ ] Correct concurrency model for the workload type
- [ ] DB access batched, indexed, N+1 removed
- [ ] Before/after measured on realistic data; regression guard added
