# Optimization patterns (measured wins only)

Apply only to code the profiler pointed at.

## Algorithms and data structures first

- Membership/lookup in a `list` is O(n): use `set`/`dict` (often 100-1000x on large inputs).
- Avoid repeated `list.insert(0, ...)`/`pop(0)`: use `collections.deque`.
- Sorting with `key=`; `heapq.nsmallest/nlargest` for top-k; `bisect` for sorted lookups.
- Remove accidental O(n^2): nested loops over the same data, `x in list` inside a loop, repeated string/list concatenation.

## Cheap constant-factor wins

- Comprehensions beat append loops (~10-30%); generator expressions when the result is consumed once (constant memory).
- Build strings with `"".join(parts)`, not `+=` in a loop.
- Use builtins (`sum`, `any`, `min`, `map` with C functions) and `itertools`.
- Hoist invariants out of loops, bind hot attributes/methods to locals; inline trivial functions only in proven hot loops (readability cost).
- `@dataclass(slots=True)` / `__slots__`: large memory savings with millions of instances (no per-instance `__dict__`).
- Stream with iterators/generators instead of loading whole files/result sets.

## Caching

```python
from functools import lru_cache, cache

@lru_cache(maxsize=1024)
def expensive(n: int) -> int: ...
expensive.cache_info(); expensive.cache_clear()
```

Gotchas: arguments must be hashable; always bound `maxsize` in long-lived processes; do not decorate methods without understanding it keeps `self` alive (use `functools.cached_property` or a per-instance cache); results must be pure/immutable. For shared/multi-process caches use Redis with TTLs.

`weakref.WeakValueDictionary` for caches that must not keep objects alive.

## Numerical work

Vectorize with NumPy/pandas/Polars instead of Python loops (10-100x). Avoid per-row `apply`; avoid converting back and forth between lists and arrays. Consider Numba/Cython/Rust (PyO3) for the last hot kernel.

## Concurrency model choice

| Workload | Use |
|----------|-----|
| I/O bound, many connections | `asyncio` (non-blocking libs) |
| I/O bound with blocking libs | `ThreadPoolExecutor` / `asyncio.to_thread` |
| CPU bound | `ProcessPoolExecutor` / `multiprocessing` (chunk work; pickling cost), or native/vectorized code |
| CPU bound, free-threaded build (3.13t+) | threads may work; verify dependencies support it |

GIL: threads do not speed up pure-Python CPU work. Size pools to cores (CPU) or to the downstream's limits (I/O).

## Database

- Batch: `executemany` / bulk insert / `COPY` instead of per-row commits (one transaction, one round trip: often 10-100x).
- Fix N+1: eager-load (`selectinload`/`joinedload`, `select_related`/`prefetch_related`) or one `IN` query.
- Index columns used in `WHERE`/`JOIN`/`ORDER BY`; check with `EXPLAIN ANALYZE`.
- Select only needed columns; paginate with keyset pagination; use connection pooling.

## Startup / import time

`python -X importtime -c "import app"`; lazy-import heavy modules in CLIs.

## Python version / interpreter

Upgrading CPython (3.11+ is notably faster) is often the cheapest win; PyPy helps long-running pure-Python workloads.
