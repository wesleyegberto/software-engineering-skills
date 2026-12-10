# Concurrency patterns

## TaskGroup (structured concurrency, 3.11+)

```python
async def fetch_all(ids: list[int]) -> list[dict]:
    async with asyncio.TaskGroup() as tg:
        tasks = [tg.create_task(fetch_user(i)) for i in ids]
    return [t.result() for t in tasks]   # failures arrive as ExceptionGroup
```

Handle with `except* ValueError:`. Any failure cancels the remaining tasks.

## gather with partial failures

```python
results = await asyncio.gather(*(risky(i) for i in ids), return_exceptions=True)
ok = [r for r in results if not isinstance(r, BaseException)]
failed = [r for r in results if isinstance(r, BaseException)]
```

Check for `CancelledError` explicitly if you cancel from outside.

## Bounded concurrency

```python
async def bounded(urls: list[str], limit: int = 5) -> list[dict]:
    sem = asyncio.Semaphore(limit)

    async def one(url: str) -> dict:
        async with sem:
            return await call_api(url)

    return await asyncio.gather(*(one(u) for u in urls))
```

For very large inputs combine with batching (see `blocking-and-io.md`) so you do not create millions of coroutine objects at once.

## Timeouts

```python
async with asyncio.timeout(2.0):      # 3.11+
    result = await slow_operation()
# raises TimeoutError; older Pythons: asyncio.wait_for(coro, timeout=2.0)
```

## Cancellation

```python
async def worker():
    try:
        while True:
            await do_work()
    except asyncio.CancelledError:
        await cleanup()      # keep it short and non-blocking
        raise                # always re-raise
```

Cancel and wait: `task.cancel(); await asyncio.gather(task, return_exceptions=True)`.

## Fire-and-forget with a strong reference

```python
_background: set[asyncio.Task] = set()

def spawn(coro) -> asyncio.Task:
    task = asyncio.create_task(coro)
    _background.add(task)
    task.add_done_callback(_background.discard)
    return task
```

Add a done callback that logs `task.exception()`, otherwise failures are only reported at garbage collection.

## Producer / consumer queue

```python
async def consumer(q: asyncio.Queue):
    while True:
        item = await q.get()
        try:
            await handle(item)
        finally:
            q.task_done()          # always, or q.join() hangs

async def run(items):
    q: asyncio.Queue = asyncio.Queue(maxsize=100)    # backpressure
    workers = [asyncio.create_task(consumer(q)) for _ in range(4)]
    for item in items:
        await q.put(item)
    await q.join()
    for w in workers:
        w.cancel()
    await asyncio.gather(*workers, return_exceptions=True)
```

## Locks

Use `asyncio.Lock` only around a read-modify-write that contains an `await`. Without an await between read and write the event loop already makes it atomic. Locks are not thread-safe; for threads use `threading.Lock`.

## Async context managers and generators

```python
@asynccontextmanager
async def connection(dsn: str):
    conn = await connect(dsn)
    try:
        yield conn
    finally:
        await conn.close()

async def pages(url: str, max_pages: int) -> AsyncIterator[dict]:
    for n in range(1, max_pages + 1):
        yield await fetch_page(url, n)
```

Close async generators you abandon early (`aclosing` from `contextlib`) so their `finally` blocks run.
