# Composition, fallbacks, testability

## Stacking decorators

```python
@traced("fetch_user_data")                 # outermost: one span for the whole operation
@with_timeout(30)                          # overall deadline across all attempts
@retry(stop=stop_after_attempt(3), wait=wait_exponential_jitter(), reraise=True)
async def fetch_user_data(user_id: str) -> dict: ...
```

For a per-attempt deadline put `with_timeout` below `retry`. Keep each decorator single-purpose and use `functools.wraps`; for sync and async variants write both or detect with `inspect.iscoroutinefunction`.

## Fail-safe default

```python
def fail_safe(default, *, log: bool = True):
    def deco(func):
        @wraps(func)
        async def wrapper(*a, **kw):
            try:
                return await func(*a, **kw)
            except Exception as exc:               # not BaseException: let cancellation through
                if log:
                    logger.warning("fallback_used", function=func.__name__, error=str(exc))
                return default
        return wrapper
    return deco

@fail_safe(default=[])
async def get_recommendations(user_id: str) -> list[str]: ...
```

Use only for non-critical data. Return an immutable or fresh default (a shared `[]` default is a shared mutable object). Emit a metric for fallbacks so silent degradation is visible. Other fallbacks: serve stale cache, reduced feature set.

## Circuit breaker (sketch)

States: closed (calls pass) -> open after N consecutive failures or an error-rate threshold (calls fail fast for a cool-down) -> half-open (allow a probe; success closes, failure reopens).

```python
class CircuitBreaker:
    def __init__(self, threshold: int = 5, reset_after: float = 30.0):
        self.threshold, self.reset_after = threshold, reset_after
        self.failures, self.opened_at = 0, None

    def allow(self) -> bool:
        if self.opened_at is None:
            return True
        # After the cool-down, calls are allowed again (half-open). A real half-open state
        # should admit a single probe at a time (add a flag/lock) and reopen on its failure.
        return time.monotonic() - self.opened_at >= self.reset_after

    def record(self, ok: bool) -> None:
        if ok:
            self.failures, self.opened_at = 0, None
        else:
            self.failures += 1
            if self.failures >= self.threshold:
                self.opened_at = time.monotonic()
```

Prefer a maintained library (`aiobreaker`, `pybreaker`) or the platform (service mesh, gateway) over hand-rolling; one breaker per dependency, shared across requests, and expose its state as a metric. Never count client errors (4xx) as failures.

## Dependency injection for tests

```python
class Logger(Protocol):
    def info(self, msg: str, **kw) -> None: ...
    def error(self, msg: str, **kw) -> None: ...

@dataclass
class UserService:
    repository: UserRepository
    logger: Logger
    metrics: MetricsClient
```

Pass infrastructure through constructors; tests supply fakes, and retry tests patch the wait (`monkeypatch.setattr(fetch.retry, "wait", wait_none())` for tenacity) so they run instantly.
