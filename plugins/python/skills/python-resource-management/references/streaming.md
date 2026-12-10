# Streaming with accumulated state

## Yield chunks, keep the total

```python
def stream_with_accumulation(response) -> Generator[tuple[str, str], None, str]:
    chunks: list[str] = []
    for chunk in response.iter_content():
        chunks.append(chunk)
        yield "".join(chunks), chunk        # (accumulated, new_chunk) - O(n^2) if called per chunk on huge streams
    return "".join(chunks)                  # generator return value
```

If consumers only need the delta, yield just the chunk and expose the total via a result object; joining per chunk is quadratic.

```python
@dataclass
class StreamingResult:
    chunks: list[str] = field(default_factory=list)
    finalized: bool = False

    def add(self, chunk: str) -> None:
        if self.finalized:
            raise RuntimeError("stream already finalized")
        self.chunks.append(chunk)

    @property
    def content(self) -> str:
        return "".join(self.chunks)
```

## Accumulating strings

`content += chunk` in a loop copies the string each time; collect in a list and `"".join` once.

## Metrics: time to first byte

```python
def stream_with_metrics(response) -> Generator[str, None, dict]:
    start = time.perf_counter()
    first: float | None = None
    count = size = 0
    for chunk in response.iter_content():
        if first is None:
            first = time.perf_counter() - start
        count += 1
        size += len(chunk.encode())
        yield chunk
    return {
        "ttfb_ms": round((first or 0) * 1000, 2),
        "total_ms": round((time.perf_counter() - start) * 1000, 2),
        "chunks": count,
        "bytes": size,
    }
```

Read the return value with `yield from` in a wrapper generator or catch `StopIteration.value`; if that is awkward for callers, log the metrics in a `finally` instead.

## Cleanup

- Wrap the source in `with closing(response):` (or `async with`) so the connection is released when the consumer stops early.
- A generator abandoned mid-way runs its `finally` only when closed or garbage collected; call `gen.close()` / use `aclosing` for deterministic release.
- On client disconnect (`BrokenPipeError`, `asyncio.CancelledError`) stop producing and release upstream resources.
