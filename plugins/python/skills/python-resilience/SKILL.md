---
name: python-resilience
description: Resilience rules for calls to unreliable dependencies in Python - what to retry (transient vs permanent errors), tenacity backoff with jitter and bounded attempts/duration, timeouts on every network call, retry-layer ownership, HTTP status retries, idempotency, fail-safe defaults and testable infrastructure decorators. Use when adding retries, backoff or timeouts, handling 429/5xx or transient failures, designing circuit breakers or fallbacks, or reviewing retry logic.
metadata:
  scope: implementation
  version: "2.0.0"
---

# Python Resilience

Rules for surviving flaky dependencies without amplifying outages.

## References

| Load | When |
|------|------|
| `references/retry-and-timeouts.md` | Tenacity recipes (exceptions, status codes, combined, logging), timeout decorator, `Retry-After`, idempotency |
| `references/composition-and-fallbacks.md` | Stacking infrastructure decorators, fail-safe defaults, circuit breaker sketch, dependency injection for testing |

## Decide first: should this be retried?

| Failure | Retry? |
|---------|--------|
| Connection error, read/connect timeout, DNS failure | Yes |
| HTTP 429 (honor `Retry-After`), 502, 503, 504 | Yes |
| HTTP 500 | Only if the operation is idempotent |
| HTTP 400/401/403/404/422 | No (permanent) |
| `ValueError`, `TypeError`, validation errors | No (bugs) |
| Non-idempotent write (payment, email, order) | Only with an idempotency key or after verifying state |

## Rules

- Whitelist retryable exceptions; never `retry_if_exception` on `Exception`.
- Bound both attempts and time: `stop_after_attempt(5) | stop_after_delay(60)`; the total must fit inside the caller's own deadline.
- Exponential backoff with jitter (`wait_exponential_jitter(initial=1, max=30)`); fixed or no wait causes thundering herds.
- Set a timeout on every network call (connect and read separately when the client allows). A retry without a timeout just hangs longer.
- Retry at one layer only. Retrying in the client, the service and the caller multiplies attempts (3x3x3 = 27). Pick the layer closest to the call that knows idempotency; others fail fast.
- In async code use tenacity's async support (`@retry` on `async def` works; it uses `asyncio.sleep`); do not use blocking `time.sleep` backoff.
- `reraise=True` so callers see the real exception instead of `RetryError`.
- Log every retry (attempt, exception type, next wait) at WARNING and count retries as a metric; a rising retry rate is the early alarm.
- Cap concurrency against a struggling dependency (semaphore/bulkhead) and consider a circuit breaker when failures are sustained; retries alone worsen an outage.
- Non-critical enrichments (recommendations, cache warmups) get a fail-safe default; critical paths fail loudly.
- Keep infrastructure (retry, timeout, tracing) in decorators or a client wrapper, not inline in business functions; inject loggers/metrics so tests can use fakes.

## Gotchas

- Retrying inside a transaction retries on a poisoned transaction; retry the whole unit of work instead.
- Retries on streaming/generator calls replay partial output; only retry before the first byte or buffer the result.
- `retry_if_result` needs the call to return the response instead of raising; with `raise_for_status()` inside, switch to exception-based retry on `httpx.HTTPStatusError` and inspect the status.
- Do not retry on `asyncio.CancelledError`; tenacity does not by default, custom predicates must not either.
- Libraries often have built-in retries (urllib3 `Retry`, boto3, SDK clients); configure those instead of wrapping them again.
- Decorator order matters: the outermost runs first. `@traced @with_timeout @retry` puts the timeout around all attempts; put the timeout inside `retry` for a per-attempt deadline.

## Checklist

- [ ] Each retried call is idempotent or protected by an idempotency key.
- [ ] Retryable exception/status set is explicit and minimal.
- [ ] Attempts, total duration, and per-attempt timeout are all bounded.
- [ ] Backoff has jitter; `Retry-After` is honored for 429/503.
- [ ] Exactly one retry layer in the call chain.
- [ ] Retries logged and counted; terminal failure surfaces the original error.
- [ ] Tests run with zero wait (patch `wait`/`sleep`) and cover success-after-retry and exhaustion.
