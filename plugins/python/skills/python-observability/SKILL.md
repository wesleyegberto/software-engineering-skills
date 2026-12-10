---
name: python-observability
description: Python observability conventions - structured JSON logging with structlog, log-level semantics, correlation ID propagation via contextvars, Prometheus golden-signal metrics with bounded label cardinality, and OpenTelemetry tracing. Use when adding logging, metrics or tracing to a Python service, propagating request IDs across services, choosing log levels, or debugging production behavior without redeploying.
metadata:
  scope: infrastructure
  version: "2.0.0"
---

# Python Observability

Instrumentation conventions so production failures can be explained ("what, where, why") from telemetry alone.

## References

| Load | When |
|------|------|
| `references/logging-and-correlation.md` | structlog configuration, standard fields, correlation ID middleware and outbound propagation, timing context manager |
| `references/metrics-and-tracing.md` | Prometheus golden signals, request-tracking decorator, cardinality rules, OpenTelemetry setup and spans |

## Which signal for which question

| Question | Signal |
|----------|--------|
| What happened in this one request/job? | Structured log with correlation ID |
| Is the service healthy / how often does it fail? | Metrics (rate, errors, latency histogram, saturation) |
| Where did the time go across services? | Distributed trace |
| Which user/order was affected? | Logs (high-cardinality data belongs here, never in metric labels) |

## Conventions

- Production: JSON logs to stdout; local dev: console renderer. Configure once at startup, `cache_logger_on_first_use=True`.
- Event names are constant short strings (`"order_created"`); variable data goes in fields, not in the message (keeps logs groupable).
- Standard fields on every entry: `timestamp`, `level`, `service`, `correlation_id`, plus `operation`, `duration_ms`, `error_type` where relevant.
- Levels: DEBUG diagnostics; INFO lifecycle and business events; WARNING recoverable anomalies (retry, fallback, limit approaching); ERROR needs human attention. Expected outcomes (wrong password, 404, validation failure) are INFO/WARNING, never ERROR.
- Log an exception once, at the boundary that handles it (with `exc_info`/`format_exc_info`); do not log-and-reraise at every layer.
- Never log secrets, tokens, full card numbers, or raw PII; add a redaction processor and test it.
- Correlation ID: accept `X-Correlation-ID` at ingress or generate one, bind it with `structlog.contextvars.bind_contextvars`, return it in the response, forward it on every outbound call and queue message. Clear contextvars per request (`clear_contextvars()`) so values do not leak between requests on reused workers.
- Metrics: Counter for events, Histogram for durations (choose buckets around your SLO), Gauge for current levels. Name with base units (`_seconds`, `_bytes`, `_total`).
- Labels must be bounded (method, route template, status class, tier). Use the route template (`/users/{id}`), never the raw path; never user IDs, emails, or trace IDs.
- Tracing: one tracer per module, spans for I/O boundaries (HTTP, DB, queue), attributes in `namespace.key` form, record exceptions on spans; prefer auto-instrumentation libraries (`opentelemetry-instrumentation-fastapi`, `-httpx`, `-sqlalchemy`) over hand-written spans, and add manual spans only for business steps.
- Keep instrumentation out of business logic: middleware, decorators, context managers.

## Gotchas

- `time.perf_counter()` for durations, not `time.time()`.
- `contextvars` propagate into asyncio tasks but not automatically into threads you start yourself; use `contextvars.copy_context().run`.
- Multi-process servers (gunicorn) need Prometheus multiprocess mode or a per-process scrape strategy.
- Sampling: trace 100% in dev, a ratio in production; keep error traces via tail sampling at the collector.
- stdlib `logging` from third-party libs bypasses structlog; route it through `structlog.stdlib.ProcessorFormatter` so output stays JSON.
- OpenTelemetry APIs move; check the current Python docs before copying setup code.

## Checklist

- [ ] Logs are JSON, with correlation ID on every line of a request.
- [ ] ID propagated to downstream HTTP calls, jobs and messages.
- [ ] Latency, traffic, errors, saturation exist for each service boundary.
- [ ] No unbounded label values; route templates used.
- [ ] No secrets/PII in logs; levels follow the convention.
- [ ] Health/readiness endpoints exist and are excluded from noisy logs/traces.
- [ ] Alerts defined on SLO-style metrics (error ratio, latency percentile), not just dashboards.
