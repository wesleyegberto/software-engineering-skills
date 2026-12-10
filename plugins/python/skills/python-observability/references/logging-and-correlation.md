# Logging and correlation

## structlog setup

```python
def configure_logging(level: str = "INFO", json_logs: bool = True) -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer() if json_logs else structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(getattr(logging, level.upper())),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
```

Call once at startup. Bind static fields (`service`, `version`, `env`) with `bind_contextvars` or `logger.bind`.

## Request logging

```python
logger.info("request_completed", method=req.method, path=route_template,
            status_code=resp.status_code, duration_ms=elapsed_ms)
logger.error("payment_failed", order_id=order.id, provider="stripe", exc_info=True)
```

Fields are keyword arguments, the event name is a constant. `correlation_id` comes from contextvars via `merge_contextvars`, so you do not pass it by hand.

## Correlation ID middleware (FastAPI/Starlette)

```python
@app.middleware("http")
async def correlation_middleware(request: Request, call_next):
    cid = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(correlation_id=cid)
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = cid
    return response
```

Validate or length-limit incoming IDs (they are user-controlled and end up in logs).

Outbound propagation:

```python
cid = structlog.contextvars.get_contextvars().get("correlation_id")
await client.post(url, json=data, headers={"X-Correlation-ID": cid})
```

Better: an httpx event hook or transport wrapper that injects the header for every call. Put the ID in message headers for Kafka/SQS/Celery and re-bind it in the consumer. If OpenTelemetry is on, the trace ID (`traceparent`) can serve as the correlation ID; log it as `trace_id`.

## Timing context manager

```python
@contextmanager
def timed_operation(name: str, **fields):
    start = time.perf_counter()
    try:
        yield
    except Exception:
        logger.error("operation_failed", operation=name,
                     duration_ms=round((time.perf_counter() - start) * 1000, 2), **fields, exc_info=True)
        raise
    else:
        logger.info("operation_completed", operation=name,
                    duration_ms=round((time.perf_counter() - start) * 1000, 2), **fields)
```

## Redaction

Add a processor before the renderer that masks keys such as `password`, `token`, `authorization`, `card_number`, and test it with a fixture event.

## stdlib logging bridge

Use `structlog.stdlib.ProcessorFormatter` as the formatter of a root `logging` handler so uvicorn/SQLAlchemy/third-party logs share the JSON format and contextvars.
