# Anti-Pattern Catalogue — BAD / GOOD pairs

Only the non-obvious entries; the obvious ones (bare `except: pass`, unclosed files, missing hints) are in the `SKILL.md` checklist.

## Double retry

```python
# BAD: app-level retry on top of a client that already retries -> 3 x 3 = 9 attempts, hammers a struggling service
@retry(max_attempts=3)
def call_service():
    return client.request()      # client configured with retries=3
```
Retry at exactly one layer. Check the SDK/HTTP adapter/gateway/queue defaults before adding a decorator.

## Scattered timeout/retry logic

```python
# BAD: each function re-implements try/except Timeout with its own value
def fetch_user(uid):
    try:
        return requests.get(url, timeout=30)
    except Timeout:
        logger.warning("timeout"); return None   # also hides the failure from the caller
```
Centralize in one client wrapper or decorator (`@retry(stop=stop_after_attempt(3), wait=wait_exponential())`) and let the final failure propagate.

## Ignored partial failures

```python
# BAD: one bad item aborts the batch and loses the completed work
def process_batch(items):
    return [process(i) for i in items]

# GOOD: record per-item outcome
def process_batch(items) -> BatchResult:
    ok, failed = {}, {}
    for idx, item in enumerate(items):
        try:
            ok[idx] = process(item)
        except Exception as e:           # boundary of an isolated unit of work
            failed[idx] = e
    return BatchResult(ok, failed)
```
Catching `Exception` is acceptable here only because each failure is stored and reported.

## Blocking in async

```python
# BAD: freezes the whole event loop
async def fetch_data():
    time.sleep(1); requests.get(url)

# GOOD
async def fetch_data():
    await asyncio.sleep(1)
    async with httpx.AsyncClient() as client:
        await client.get(url)
```
For unavoidable sync libraries use `await asyncio.to_thread(fn, ...)`.

## Hard-coded configuration

`DB_HOST = "prod-db.example.com"`, `API_KEY = "sk-..."` in source. Move to typed settings (`pydantic-settings`), see `python:python-configuration`.

## Exposed internal types / mixed I/O and logic

Returning an ORM model from a handler, or running SQL inside a pricing rule. Map to response schemas; pass values into pure functions. Layout in `python:python-design-patterns`.

## Missing input validation

`User(**data)` on raw dicts fails deep in the stack with an unrelated error. Validate at the boundary (`CreateUserInput.model_validate(data)`), see `python:python-error-handling`.

## Over-mocking

```python
# BAD: every collaborator is Mock(); the test only checks that mocks were called
def test_user_service():
    svc = UserService(Mock(), Mock(), Mock(), Mock())
```
Use in-memory fakes for your own repositories/caches and one integration test per critical path; mock only the network boundary you do not own.

## Happy-path-only tests

For each public behavior add at least: invalid input (`pytest.raises(..., match=...)`), the duplicate/conflict case, and the boundary value.
