---
name: python-background-jobs
description: Python background jobs and task queues (Celery, RQ, Dramatiq, SQS) — enqueue and return a job id, idempotent at-least-once tasks, retry/timeout settings, job state tracking, dead-letter queues, status polling, task workflows. Use when moving long-running or unreliable work (emails, webhooks, exports, media, external integrations) out of the request cycle, designing retries for workers, or debugging duplicated/lost/stuck jobs.
metadata:
  scope: implementation
  version: "2.0.0"
---

# Python Background Jobs & Task Queues

The API validates, persists a job record, enqueues, and returns a job id (HTTP 202). Workers run tasks at-least-once, so every task must be safe to run twice. Code templates (Celery) are in `references/celery-patterns.md`.

## References

| Load | When |
|------|------|
| `references/celery-patterns.md` | You need Celery config values, retry/backoff decorator, idempotent task, state repository transitions, DLQ, status endpoint, chain/group/chord, or RQ/Dramatiq/cloud alternatives |

## Decisions

| Question | Rule |
|----------|------|
| Queue it at all? | Yes if > a few seconds, calls an unreliable third party, or must survive a client disconnect. Sub-second work stays inline. |
| Which tool? | Already have Celery/RQ/SQS in the project: use it. New and simple: RQ or Dramatiq. Already on a cloud: its native queue. Do not add a second queue system. |
| FastAPI `BackgroundTasks` vs queue? | `BackgroundTasks` runs in the web process and is lost on restart: only for cheap, loss-tolerable work. |
| What goes in the message? | Ids and small params; the worker reloads state. No ORM objects, no large payloads, no secrets. |
| Which failures retry? | Transient (timeouts, 5xx, connection) with exponential backoff + jitter and a max. Permanent (validation, declined, 4xx) never retry; mark failed. |
| Acks | Late ack (`acks_late`) for tasks that must not be lost; requires idempotency. |
| Exhausted retries | Dead-letter with payload and error; alert on depth; provide a replay path. |
| Needs result? | Persist it in your own job table; do not rely on the broker/result backend for business data. |

## Conventions

- Every task is idempotent: state check, idempotency key on external calls, or upsert. Duplicates are normal, not a bug.
- Job states `pending -> running -> succeeded | failed`; transitions are conditional updates so redelivery cannot regress a finished job.
- Set both soft and hard time limits; the soft limit is where cleanup happens.
- Commit the DB transaction before enqueueing (or use an outbox), else workers race the commit.
- One queue per workload class (fast vs slow) so slow jobs do not starve fast ones; `prefetch_multiplier=1` for long tasks.
- Log with `job_id`/`task_id` on every state change and propagate the trace/correlation id in task headers.
- Task functions stay thin: call a service function that is unit-testable without the broker (`task_always_eager` is not a substitute for integration tests).

## Gotchas

- Visibility timeout (SQS, Redis broker) shorter than the task duration causes duplicate concurrent execution.
- Retrying the whole task after a partial side effect repeats the side effect unless each step is idempotent.
- `datetime.utcnow()` is naive; use `datetime.now(UTC)`.
- Worker crash with early ack loses the task silently.
- Unbounded retries plus a poison message block a queue; cap them and DLQ.
- Large chord/group fan-outs flood the result backend; batch ids instead.
- Changing a task's signature while messages are in flight breaks old messages; add optional params or a new task name.

## Checklist

- [ ] Endpoint returns a job id and a poll URL; job row committed before enqueue
- [ ] Task is idempotent and tested by running it twice
- [ ] Retry only transient errors, with backoff, jitter and a cap; permanent errors fail fast
- [ ] Soft and hard time limits set; ack policy chosen deliberately
- [ ] DLQ or failed-job store with alerting and a replay path
- [ ] Status endpoint exposes terminal state, result or error
- [ ] Queue depth and task failure rate monitored (`python:python-observability`)
