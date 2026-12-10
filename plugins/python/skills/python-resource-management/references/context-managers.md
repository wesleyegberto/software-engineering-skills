# Context manager patterns

## Class-based (reusable, inspectable)

```python
class DatabaseConnection:
    def __init__(self, dsn: str) -> None:
        self._dsn = dsn
        self._conn: Connection | None = None

    def connect(self) -> None:
        self._conn = psycopg.connect(self._dsn)

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None          # idempotent close

    def __enter__(self) -> "DatabaseConnection":
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
```

Keep `close()` idempotent; support both `with` and explicit `try/finally`.

## Async pool

```python
class AsyncDatabasePool:
    async def __aenter__(self):
        self._pool = await asyncpg.create_pool(self._dsn, min_size=1, max_size=10)
        return self

    async def __aexit__(self, *exc) -> None:
        if self._pool is not None:
            await self._pool.close()
```

## Generator-based

```python
@contextmanager
def timed_block(name: str):
    start = time.perf_counter()
    try:
        yield
    finally:
        logger.info("done", block=name, seconds=round(time.perf_counter() - start, 3))

@asynccontextmanager
async def transaction(conn):
    await conn.execute("BEGIN")
    try:
        yield conn
        await conn.execute("COMMIT")
    except BaseException:
        await conn.execute("ROLLBACK")
        raise
```

## Unconditional cleanup of several things

```python
def __exit__(self, exc_type, exc, tb) -> None:
    if self._file is not None:
        self._file.close()
    for tmp in self._temp_files:
        try:
            tmp.unlink()
        except OSError:
            logger.warning("temp cleanup failed", path=str(tmp))   # best effort, never raise
```

## Selective suppression

```python
def __exit__(self, exc_type, exc, tb) -> bool:
    self._stream.close()
    return exc_type is not None and issubclass(exc_type, BrokenPipeError)  # only this one (exc_type is None on success); everything else propagates
```

Equivalent for blocks: `with contextlib.suppress(FileNotFoundError): path.unlink()`.

## ExitStack for dynamic sets

```python
with ExitStack() as stack:
    files = [stack.enter_context(open(p)) for p in paths]
    return [f.read() for f in files]          # all closed even if one open() fails midway

async with AsyncExitStack() as stack:
    conns = [await stack.enter_async_context(connect(h)) for h in hosts]
```

Also `stack.callback(fn, *args)` for arbitrary cleanup, and `stack.pop_all()` to transfer ownership when setup succeeds (return the closer to the caller).
