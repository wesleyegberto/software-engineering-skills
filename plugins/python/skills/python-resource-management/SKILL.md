---
name: python-resource-management
description: Deterministic resource cleanup in Python - custom sync/async context managers, ExitStack for dynamic resource sets, exception suppression rules, transaction scopes, and streaming responses with accumulated state and metrics. Use when managing connections, pools, file handles, temp files or locks, writing __enter__/__exit__ or @contextmanager code, handling partial-failure cleanup, or building streaming/generator pipelines.
metadata:
  scope: implementation
  version: "2.0.0"
---

# Python Resource Management

Release resources deterministically, on every path. Assumes you know `with`; this covers which form to pick and the traps.

## References

| Load | When |
|------|------|
| `references/context-managers.md` | Writing class-based, `@contextmanager`, async, transactional or ExitStack-based managers; selective suppression |
| `references/streaming.md` | Streaming responses, generators with return values, accumulating chunks, time-to-first-byte metrics |

## Which form to use

| Situation | Choice |
|-----------|--------|
| Acquire/release around a block, no state to expose | `@contextmanager` with `try/finally` around `yield` |
| Object that is also usable outside `with` (connect/close methods), reusable, or needs inspection | Class with `__enter__`/`__exit__` (and public `close()`) |
| Async resource (pool, client, transaction) | `@asynccontextmanager` or `__aenter__`/`__aexit__` |
| Unknown number of resources, or conditional ones | `ExitStack` / `AsyncExitStack` |
| Something with a `.close()` but no `with` support | `contextlib.closing` / `aclosing` |
| Ignore a specific error | `contextlib.suppress(X)`; never a blanket suppress |
| Process-wide resource (HTTP client, pool) | Create once in app lifespan, close at shutdown; do not open per request |

## Rules

- Put the `yield` inside `try/finally`; otherwise cleanup is skipped when the body raises.
- `__exit__` returns `None`/`False` unless suppression is intentional and documented; suppress only a named exception type (for example `BrokenPipeError` on client disconnect).
- Cleanup must not mask the original error: log secondary cleanup failures, do not raise them from `finally` (or use `ExitStack`, which chains).
- A failed `__enter__` never calls `__exit__`, so release partial acquisitions inside `__enter__` itself.
- Transactions: commit on success, rollback on `Exception` and re-raise; `BaseException` (cancellation) should also roll back.
- Async: do not `await` long operations in `__aexit__` without a timeout; under cancellation they hang shutdown.
- Do not yield across a context manager inside a generator you may abandon; use `aclosing`/`closing` or ensure the generator is closed.
- Return a generator's final value via `return` (retrieved from `StopIteration.value`), or yield a final summary chunk; document which.
- Build strings from streams with `list.append` + `"".join`, not `+=`.

## Checklist

- [ ] Every open/connect/acquire is inside a context manager or paired with `finally`.
- [ ] No file/socket/connection returned from a function whose `with` block already closed it.
- [ ] Temp files and directories use `tempfile` context managers.
- [ ] Locks use `with lock:`, never bare `acquire()` without `finally`.
- [ ] Tests cover the cleanup on exception path (assert closed/rolled back).
- [ ] Pools sized and closed at shutdown; no per-request pool creation.
