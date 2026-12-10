# Background Job Patterns (Celery examples)

Examples use Celery; the same ideas apply to RQ, Dramatiq, SQS or Cloud Tasks.

## Job record + immediate response

```python
class JobStatus(Enum):
    PENDING = "pending"; RUNNING = "running"; SUCCEEDED = "succeeded"; FAILED = "failed"

async def start_export(request: ExportRequest) -> JobResponse:
    job_id = str(uuid4())
    await jobs_repo.create(Job(id=job_id, status=JobStatus.PENDING, created_at=datetime.now(UTC)))
    await task_queue.enqueue("export_data", job_id=job_id, params=request.model_dump())
    return JobResponse(job_id=job_id, status="pending", poll_url=f"/jobs/{job_id}")   # HTTP 202
```
Commit the job row before enqueueing (or enqueue after commit / use an outbox); otherwise the worker can run before the row exists.

Pass ids and small parameters in the message, not large objects; the worker re-reads current state.

## Celery configuration

```python
app.conf.update(
    task_time_limit=3600,            # hard kill
    task_soft_time_limit=3000,       # raises SoftTimeLimitExceeded: clean up here
    task_acks_late=True,             # ack after finishing: crash => redelivery (needs idempotent tasks)
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,    # fair dispatch for long tasks
)

@app.task(bind=True, max_retries=3, autoretry_for=(ConnectionError, TimeoutError),
          retry_backoff=True, retry_jitter=True)
def process_payment(self, payment_id: str) -> dict:
    try:
        return {"status": "success", "transaction_id": payment_gateway.charge(payment_id).id}
    except PaymentDeclinedError as e:
        return {"status": "declined", "reason": str(e)}      # permanent: no retry
```
`retry_backoff=True` and `retry_jitter=True` give exponential delay without hand-computing `countdown`.

## Idempotent task

```python
@app.task(bind=True)
def process_order(self, order_id: str) -> None:
    order = orders_repo.get(order_id)
    if order.status == OrderStatus.COMPLETED:
        return                                                 # redelivered: no-op
    payment_provider.charge(amount=order.total, idempotency_key=f"order-{order_id}")
    orders_repo.update(order_id, status=OrderStatus.COMPLETED)
```
Strategies: check state before acting; idempotency keys for external calls; upsert (`INSERT ... ON CONFLICT`); a dedup table of processed message ids with a retention window. A check-then-act race between two workers needs a row lock or unique constraint, not just the `if`.

## State transitions

Update status with timestamps in one repository method: `RUNNING` sets `started_at`, `SUCCEEDED`/`FAILED` set `completed_at`. Make transitions conditional (`UPDATE ... WHERE id=$1 AND status='pending'`) so a redelivered task cannot move a finished job backwards. Log each transition with `job_id`.

## Dead letter handling

```python
except Exception as e:
    if self.request.retries >= self.max_retries:
        dead_letter_queue.send({"task": "process_webhook", "webhook_id": webhook_id,
                                "payload": payload, "error": str(e),
                                "attempts": self.request.retries + 1})
        return
    raise self.retry(exc=e)
```
Store enough to replay (payload, error, attempts, timestamp) and alert on DLQ depth.

## Status endpoint

`GET /jobs/{job_id}` returns status, timestamps, `result` only when succeeded, `error` only when failed, and `is_terminal` so clients know when to stop polling. 404 for unknown ids. Add `Retry-After` or a polling interval hint; for push use webhooks or SSE.

## Workflows

```python
from celery import chain, group, chord
chain(extract.s(src), transform.s(), load.s(dst))                    # A -> B -> C
group(send_email.s(e), send_sms.s(p))                                # parallel
chord([process_item.s(i) for i in ids], notify_done.s(batch_id))     # parallel then callback
```
Chords need a result backend and fail the callback if any header task fails; keep tasks small and results tiny.

## Other queues

- **RQ**: `Queue(connection=Redis()).enqueue(fn, *args)`; simplest, Redis only, built-in delayed jobs (`enqueue_in` / `enqueue_at`) and cron-style scheduling via `rq worker --with-scheduler` (RQ 1.2+).
- **Dramatiq**: `@dramatiq.actor`, sane defaults (retries, time limits) out of the box.
- **Cloud**: SQS + Lambda/worker, Cloud Tasks, Azure Functions; at-least-once with visibility timeouts, same idempotency rules.
