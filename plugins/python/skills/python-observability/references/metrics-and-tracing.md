# Metrics and tracing

## Golden signals (prometheus_client)

```python
REQUEST_LATENCY = Histogram("http_request_duration_seconds", "Request latency",
                            ["method", "route", "status"],
                            buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10])
REQUEST_COUNT = Counter("http_requests_total", "Requests", ["method", "route", "status"])
ERROR_COUNT = Counter("http_errors_total", "Errors", ["method", "route", "error_type"])
DB_POOL_USED = Gauge("db_connection_pool_used", "Connections in use")
```

Errors can also be derived from `REQUEST_COUNT` with `status=~"5.."`; a separate error counter is useful for exception types. Tune buckets to your latency SLO (put a bucket boundary at the SLO threshold).

## Tracking decorator / middleware

```python
def track_request(func):
    @wraps(func)
    async def wrapper(request: Request, *args, **kwargs):
        start, status = time.perf_counter(), "500"
        route = request.scope.get("route").path if request.scope.get("route") else "unmatched"
        try:
            response = await func(request, *args, **kwargs)
            status = str(response.status_code)
            return response
        except Exception as exc:
            ERROR_COUNT.labels(request.method, route, type(exc).__name__).inc()
            raise
        finally:
            REQUEST_COUNT.labels(request.method, route, status).inc()
            REQUEST_LATENCY.labels(request.method, route, status).observe(time.perf_counter() - start)
    return wrapper
```

Prefer a ready middleware (`prometheus-fastapi-instrumentator`, OpenTelemetry metrics) when available.

## Cardinality

```python
# BAD: one time series per user
REQUEST_COUNT.labels(method="GET", user_id=user.id)
# GOOD: bounded sets only
REQUEST_COUNT.labels(method="GET", route="/users/{id}", status="200")
```

Each label combination is a series; budget them (labels multiplied together). Need per-user detail: log it, or bucket by tier/plan. Raw paths with IDs and exception messages are also unbounded.

## Multiprocess servers

With gunicorn/uvicorn workers set `PROMETHEUS_MULTIPROC_DIR` and use `MultiProcessCollector`, or expose one metrics port per worker.

## OpenTelemetry tracing

```python
def configure_tracing(service_name: str, otlp_endpoint: str) -> None:
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=otlp_endpoint)))
    trace.set_tracer_provider(provider)

tracer = trace.get_tracer(__name__)

async def process_order(order_id: str):
    with tracer.start_as_current_span("process_order") as span:
        span.set_attribute("order.id", order_id)
        with tracer.start_as_current_span("charge_payment"):
            await charge(order_id)
```

- Set `service.name` on the Resource; without it traces are unusable.
- Auto-instrument frameworks and clients first (`FastAPIInstrumentor`, `HTTPXClientInstrumentor`, `SQLAlchemyInstrumentor`); add manual spans for business steps.
- On errors: `span.record_exception(exc)` and `span.set_status(Status(StatusCode.ERROR))`.
- Context propagates across services through the W3C `traceparent` header; inject it into queue messages manually (`propagate.inject`).
- Use `ParentBased(TraceIdRatioBased(ratio))` sampling in production.
- Log `trace_id`/`span_id` in log lines to jump from a log to its trace.
- The OTel Python API changes between versions; confirm against current docs.
