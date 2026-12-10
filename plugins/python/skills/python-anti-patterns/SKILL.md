---
name: python-anti-patterns
description: Review checklist of common Python mistakes to avoid — double/scattered retries, silent exception swallowing, aborted batches, blocking calls in async, leaked ORM models, I/O mixed into business logic, hard-coded config, untyped APIs, over-mocked and happy-path-only tests. Use when doing a pre-merge self-check on code you wrote or when debugging problems that may come from a known bad practice. For positive structure guidance use python:python-design-patterns; for a formal severity-rated PR review use python:python-code-review.
metadata:
  scope: review
  version: "2.0.0"
---

# Python Anti-Patterns Checklist

Scan finished code against this list before declaring it done. It says what to avoid and the one-line fix; BAD/GOOD code for the non-obvious items is in `references/catalogue.md`.

Neighbors: `python:python-design-patterns` (how to structure), `python:python-code-style` (lint/naming/docstrings), `python:python-code-review` (full review with severities and report format; this checklist is a lighter self-check).

## References

| Load | When |
|------|------|
| `references/catalogue.md` | You found a candidate issue and want the BAD/GOOD form or the reasoning (double retry, partial failures, async blocking, over-mocking) |

## Checklist with fixes

| Check | Fix | Deeper skill |
|-------|-----|--------------|
| Timeout/retry logic copy-pasted per call site | One client wrapper or decorator | `python:python-resilience` |
| Retries at more than one layer (app + SDK + gateway) | Retry at a single layer; check library defaults | `python:python-resilience` |
| Hard-coded config or secrets | Typed settings from env | `python:python-configuration` |
| ORM/protobuf model returned from API | Response schema/DTO | `python:python-design-patterns` |
| SQL/HTTP inside business rules | Pure function + repository | `python:python-design-patterns` |
| `except Exception: pass` / `except:` | Catch specific, log or re-raise with `from` | `python:python-error-handling` |
| Batch aborts on first failure | Collect per-item results | `python:python-error-handling` |
| Raw dict flows deep before failing | Validate at the boundary | `python:python-error-handling` |
| `open()`/connections without `with` | Context manager | `python:python-resource-management` |
| `time.sleep`, `requests`, blocking DB driver in `async def` | Async library or `asyncio.to_thread` | `python:python-async-patterns` |
| Untyped public functions, bare `list`/`dict` | Annotate with parameters | `python:python-type-safety` |
| Mutable default argument (`def f(x=[])`) | `None` sentinel or `default_factory` | |
| Datetime without timezone (`utcnow()`) | `datetime.now(UTC)` | |
| Tests only cover success | Add invalid, conflict and boundary cases | `python:python-testing-patterns` |
| Every collaborator mocked | Fakes for own code, mock only external boundaries | `python:python-testing-patterns` |
| Fire-and-forget `asyncio.create_task` without keeping a reference | Hold the task / use `TaskGroup` | `python:python-async-patterns` |

## How to use

1. Run the table against the diff, not the whole repo.
2. For each hit, apply the fix or record why it is intentional (e.g. `except Exception` at a batch item boundary that stores the error).
3. Do not report style nits here; those belong to the formatter and `python:python-code-style`.

## Gotchas

- `except Exception` is legitimate at isolation boundaries (per-item batch loop, worker top level, request middleware) when the error is recorded; flag it only when it is swallowed.
- Double retry is easy to miss because the second retry lives in configuration (SDK default, service mesh, queue redelivery), not in your code.
- Over-mocking and happy-path-only tests pass CI and fail in production; they rarely appear in linters.
