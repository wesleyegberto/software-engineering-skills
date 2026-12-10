# Blocking code, pools, I/O fan-out, tests

## Offloading blocking code

```python
text = await asyncio.to_thread(Path(path).read_text)        # sync library, file I/O
result = await asyncio.to_thread(sync_client.process, data)

loop = asyncio.get_running_loop()
with ProcessPoolExecutor() as pool:                         # CPU-bound
    out = await loop.run_in_executor(pool, cpu_heavy, payload)
```

- Threads share the GIL: they fix blocking, not CPU speed. Use a process pool for CPU work and create the pool once, not per call.
- The default thread pool is small (`min(32, cpu+4)`); a flood of `to_thread` calls queues up. Bound it with a semaphore.
- Sync DB driver in an async app: prefer an async driver (asyncpg, psycopg async) over `to_thread`.

## Connection pooling

```python
connector = aiohttp.TCPConnector(limit=100, limit_per_host=10)
async with aiohttp.ClientSession(connector=connector, timeout=aiohttp.ClientTimeout(total=10)) as session:
    ...
```

Create the session/client once per application (FastAPI lifespan), never per request.

## Concurrent fan-out with error isolation

```python
async def fetch(session, url) -> dict:
    try:
        async with session.get(url) as r:
            return {"url": url, "status": r.status, "body": await r.text()}
    except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
        return {"url": url, "error": repr(exc)}
```

Catch specific exceptions (not bare `Exception`) so cancellation and programming errors still propagate.

## Batching

```python
for i in range(0, len(items), batch_size):
    batch = items[i:i + batch_size]
    await asyncio.gather(*(process(x) for x in batch))
```

Simple and bounded; a semaphore or queue keeps the pipe fuller when item durations vary.

## Independent calls in one request

Run independent awaits together (`gather(user, orders, profile)`) instead of sequentially. Use parameterized queries, not f-string SQL.

## WebSocket broadcast

```python
async def broadcast(self, message: str):
    clients = list(self.clients)  # one snapshot for both gather and zip
    results = await asyncio.gather(
        *(c.send(message) for c in clients), return_exceptions=True)
    for client, res in zip(clients, results):
        if isinstance(res, Exception):
            self.clients.discard(client)
```

Iterate over a copy of the client set, register/unregister in `try/finally`, and drop slow or failed clients rather than blocking everyone.

## Testing async code

```python
@pytest.mark.asyncio
async def test_timeout():
    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(slow_operation(5), timeout=0.1)
```

- Set `asyncio_mode = "auto"` in pytest config to drop the marker.
- Never use real sleeps for timing; patch `asyncio.sleep` or use short deadlines.
- Test cancellation: start the task, `task.cancel()`, assert cleanup ran and `CancelledError` propagated.
- Use `AsyncMock` for async collaborators.
