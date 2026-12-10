# Async, time, retries, database, property-based, CI

## Async tests

pytest-asyncio: `@pytest.mark.asyncio` per test, or `asyncio_mode = "auto"` in config (then async fixtures need no decorator; in strict mode use `@pytest_asyncio.fixture`). Use `asyncio.gather` in a test to exercise concurrency; use `AsyncMock` for awaited collaborators.

## Retry behaviour

```python
client = Mock()
client.request.side_effect = [ConnectionError(), ConnectionError(), {"status": "ok"}]
assert ServiceWithRetry(client, max_retries=3).fetch() == {"status": "ok"}
assert client.request.call_count == 3
```

Also test: gives up after max attempts (call_count == max), and permanent errors (`ValueError`) are NOT retried (call_count == 1). Patch `sleep`/backoff so tests stay fast.

## Time

```python
from freezegun import freeze_time

@freeze_time("2026-01-15 10:00:00")
def test_token_expiry():
    assert create_token(expires_in_seconds=3600).expires_at == datetime(2026, 1, 15, 11, 0)

with freeze_time("2026-01-01") as t:
    item = create_item()
    t.move_to("2026-01-15")
```

Prefer injecting a clock when you control the code; freezegun for code you do not.

## Database

- Function-scoped session fixture; create schema once per session, roll back a transaction per test (or `create_all` on SQLite in-memory for tiny suites).
- SQLite in-memory hides Postgres-specific behaviour (JSON ops, constraints, locking): run integration tests against the real engine (testcontainers or a CI service).
- Test constraint violations with `pytest.raises(IntegrityError)` then `session.rollback()`.

## Property-based (hypothesis)

```python
@given(st.lists(st.integers()))
def test_sort_properties(lst):
    out = sorted(lst)
    assert len(out) == len(lst) and set(out) == set(lst)
    assert all(a <= b for a, b in zip(out, out[1:]))
```

Good fits: round-trips (encode/decode), idempotence, invariants, parsers, comparing with a slow reference implementation. Pin failures with `@example(...)`.

## Markers, coverage, config

```toml
[tool.pytest.ini_options]
minversion = "8.0"
testpaths = ["tests"]
addopts = "-ra --strict-markers --strict-config"
markers = ["slow: slow tests", "integration: needs external services"]
asyncio_mode = "auto"

[tool.coverage.run]
branch = true
source = ["src"]
[tool.coverage.report]
fail_under = 80
show_missing = true
```

Run: `pytest -m "not slow"`, `pytest --cov --cov-report=term-missing`, `pytest -x --lf` while iterating, `pytest -n auto` (pytest-xdist; tests must be isolated).

## CI (GitHub Actions)

Matrix over supported Python versions; install with `uv sync --locked`; run `uv run pytest --cov`; upload coverage; run unit tests before slower integration jobs.
