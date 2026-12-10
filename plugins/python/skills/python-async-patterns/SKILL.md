---
name: python-async-patterns
description: Deep dive on asyncio concurrency design - structured concurrency with TaskGroup, bounded concurrency, timeouts and cancellation, producer/consumer queues, blocking-call offloading, async testing and event-loop pitfalls. Use when building or debugging async APIs, concurrent I/O, scrapers, WebSocket servers or background consumers, or when an async service hangs, leaks tasks or stalls the event loop. For general Python guidance use python-expert.
metadata:
  scope: implementation
  version: "2.0.0"
---

# Async Python Patterns

Design guide for asyncio code. Assumes you know `async`/`await`; this skill covers decisions and traps. The general-purpose Python skill is `python-expert`; use this one when concurrency is the core problem.

## References

| Load | When |
|------|------|
| `references/concurrency-patterns.md` | Choosing between gather / TaskGroup / queues / semaphores; timeouts; cancellation; async context managers and generators |
| `references/blocking-and-io.md` | Offloading sync code, connection pools, batching, aiohttp/httpx fan-out, WebSocket broadcast, testing async code |

## Sync vs async decision

| Situation | Choice |
|-----------|--------|
| Many concurrent network/DB calls, high-concurrency web API | `asyncio` |
| CPU-bound work | `ProcessPoolExecutor` / `multiprocessing` (threads do not help under the GIL) |
| Async service that must call a sync library | `asyncio.to_thread()` |
| Script with few connections | Stay sync |

Rule: stay fully sync or fully async within a call path. One `requests.get` or `time.sleep` inside a coroutine stalls every task on the loop.

## Choosing the concurrency primitive

| Need | Use |
|------|-----|
| Fixed set of coroutines, all must succeed, cancel siblings on first failure | `asyncio.TaskGroup` (3.11+); prefer over `gather` |
| Collect results and tolerate failures | `gather(..., return_exceptions=True)`, then inspect each result |
| Fire-and-forget background work | `create_task`, **keep a reference** (set + `add_done_callback(set.discard)`), otherwise the task can be garbage collected mid-run |
| Limit parallelism against an API or DB | `asyncio.Semaphore(n)` created once and shared; unbounded `gather` over thousands of items exhausts sockets/pool |
| Stream of work with backpressure | `asyncio.Queue(maxsize=n)` with N workers; stop workers with sentinel or cancel after `queue.join()` |
| Deadline on an operation | `asyncio.timeout(s)` (3.11+) or `wait_for`; every network call needs one |
| Shared mutable state | `asyncio.Lock`; no lock is needed between awaits that do not span a read-modify-write |

## Gotchas

- Forgetting `await` returns a coroutine object and silently does nothing (enable `-X dev` / warnings as errors in tests).
- Always re-raise `asyncio.CancelledError` after cleanup; swallowing it breaks timeouts and `TaskGroup`. It is a `BaseException`, so `except Exception` does not catch it.
- Do cleanup in `finally`; for awaits needed during cancellation cleanup use `asyncio.shield` sparingly.
- `gather` without `return_exceptions` leaves the other tasks running after the first failure.
- `asyncio.run()` cannot be called from a running loop (notebooks, some frameworks); use `await` instead.
- Do not share one `ClientSession`/`AsyncClient` per request; create one per app and close it at shutdown.
- Context variables (`contextvars`) are copied into tasks and `to_thread` workers at creation time; later changes in the parent are not seen.
- `Semaphore` limits concurrency, not rate. For requests per second use a token bucket or the library's limiter.
- Prefer `asyncio.Queue` with `maxsize` to unbounded lists of tasks for long-running consumers.

## Checklist

- [ ] Entry point uses `asyncio.run`; no nested loops.
- [ ] No blocking call inside `async def` (`requests`, `time.sleep`, sync DB driver, `open().read()` on big files, CPU loops).
- [ ] Every fan-out is bounded (semaphore, queue, batch).
- [ ] Every external call has a timeout.
- [ ] Created tasks are awaited, stored, or supervised; exceptions in them are observed.
- [ ] `CancelledError` re-raised; shutdown cancels workers and awaits them.
- [ ] Pools/clients are created once and closed in lifespan/shutdown.
- [ ] Tests use `pytest-asyncio` (or `anyio`), including a timeout and a cancellation case.
