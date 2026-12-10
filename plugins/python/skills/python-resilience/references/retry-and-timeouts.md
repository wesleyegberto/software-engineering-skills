# Retry and timeout recipes

## Transient exceptions

```python
RETRYABLE = (ConnectionError, TimeoutError, httpx.ConnectError, httpx.ReadTimeout, httpx.ConnectTimeout)

@retry(
    retry=retry_if_exception_type(RETRYABLE),
    stop=stop_after_attempt(5) | stop_after_delay(60),
    wait=wait_exponential_jitter(initial=1, max=30),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True,
)
def fetch(url: str) -> dict:
    r = httpx.get(url, timeout=httpx.Timeout(10, connect=3))
    r.raise_for_status()
    return r.json()
```

## Status-code retries

```python
RETRY_STATUS = {429, 502, 503, 504}

class RetryableStatus(Exception):
    def __init__(self, response: httpx.Response):
        self.response = response

def call(method: str, url: str, **kw) -> httpx.Response:
    r = httpx.request(method, url, timeout=30, **kw)
    if r.status_code in RETRY_STATUS:
        raise RetryableStatus(r)
    return r

call = retry(
    retry=retry_if_exception_type(RETRYABLE + (RetryableStatus,)),
    stop=stop_after_attempt(5),
    wait=wait_exponential_jitter(initial=1, max=30),
    reraise=True,
)(call)
```

Alternative: `retry_if_result(lambda r: r.status_code in RETRY_STATUS)` combined with `|` to exception predicates; with `reraise=True` an exhausted result-based retry still raises `RetryError`, so handle it.

## Honor Retry-After

```python
def wait_with_retry_after(retry_state):
    exc = retry_state.outcome.exception()
    if isinstance(exc, RetryableStatus):
        ra = exc.response.headers.get("Retry-After")
        if ra and ra.isdigit():
            return min(float(ra), 60)
    return wait_exponential_jitter(initial=1, max=30)(retry_state)
```

Pass as `wait=wait_with_retry_after`.

## Logging attempts

```python
def log_retry(rs):
    exc = rs.outcome.exception()
    logger.warning("retrying", attempt=rs.attempt_number, error_type=type(exc).__name__,
                   error=str(exc), next_wait=rs.next_action.sleep if rs.next_action else None)
```

Use as `before_sleep=log_retry`; also increment a `retries_total{dependency=...}` counter.

## Timeout decorator (async)

```python
def with_timeout(seconds: float):
    def deco(func):
        @wraps(func)
        async def wrapper(*a, **kw):
            async with asyncio.timeout(seconds):      # 3.11+; else asyncio.wait_for
                return await func(*a, **kw)
        return wrapper
    return deco
```

Prefer the HTTP client's own timeouts (connect/read/write/pool) for network calls; use a task-level timeout as the outer overall deadline.

## Idempotency

For retried writes send an `Idempotency-Key` header (stable per logical operation, generated once outside the retry loop), or make the write an upsert keyed by a natural ID. Without this, retrying a timed-out POST can double-charge or double-create.
