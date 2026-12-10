---
name: python-error-handling
description: Python error handling — fail-fast input validation, parsing to domain types at boundaries, Pydantic validation, exception hierarchies, exception chaining, partial-failure handling in batches, progress reporting. Use when implementing validation, designing custom exceptions, mapping errors to API responses, handling batch/bulk failures, or reviewing try/except blocks. For retries and timeouts use python:python-resilience.
metadata:
  scope: implementation
  version: "2.0.0"
---

# Python Error Handling

Validate early, raise specific exceptions with context, keep the cause chain, and never lose the good results of a batch because of one bad item. Code templates are in `references/patterns.md`.

## References

| Load | When |
|------|------|
| `references/patterns.md` | You need the template for boundary parsing, a Pydantic input model, an exception hierarchy, chaining, `BatchResult`, or a progress callback |

## Decisions

| Situation | Do |
|-----------|----|
| External input (HTTP body, CLI args, env, file rows) | Validate/parse once at the boundary into a typed model or enum; the inside of the system trusts types. |
| Simple scalar checks | `ValueError`/`TypeError` with value and valid range in the message; no custom class needed. |
| Several fields can be wrong | Collect all problems and raise once (Pydantic does this) so the caller fixes everything in one round trip. |
| Callers need to react differently (retry, 404, 409) | Custom exception subclass carrying structured fields; one base class per package. |
| Catching a low-level error to re-raise a domain one | `raise DomainError(...) from e`. Use `from None` only to hide pure noise. |
| Batch/bulk operation | Record success and failure per item (`BatchResult`), report summary, let the caller choose to abort. |
| Transient failure (timeout, 503) | Do not handle here; delegate to retry policy in `python:python-resilience`. |
| Programmer error (bad internal state) | Let it crash (`assert`/exception); do not convert to a result code. |

## Conventions

- Messages answer what failed, which value, and what is acceptable: `'page_size' must be 1-100, got 500`.
- Map domain exceptions to transport errors in one place (exception handler/middleware), not in every handler.
- Services raise domain errors; they never raise `HTTPException` or framework types.
- Catch at the layer that can do something useful; otherwise let it propagate.
- Use `except*`/`ExceptionGroup` handling when working with `asyncio.TaskGroup` failures.
- Log an exception once, where it is handled, with ids and counts; do not log-and-raise at every layer.

## Gotchas

- `except Exception` is only acceptable at isolation boundaries (per-item batch loop, worker/request top level) and only if the error is recorded.
- `except` clauses order matters: a `ValueError` handler before a subclass shadows it.
- Returning `None` to signal failure forces every caller to check; raise, or return an explicit result type.
- Pydantic `ValidationError` is a `ValueError` subclass; a broad `except ValueError` may swallow it unintentionally.
- Wrapping without `from e` drops the original traceback context; exceptions raised in `except` blocks chain implicitly but with a misleading "During handling..." message.
- Validate before side effects: check all inputs before the first write so a failure leaves no partial state.

## Checklist

- [ ] Inputs validated at the boundary, converted to domain types
- [ ] Exceptions are specific, carry context, and chain their cause
- [ ] No swallowed exceptions; broad catches only at isolation boundaries with the error recorded
- [ ] Batch operations return per-item results
- [ ] Error to transport mapping lives in one place
- [ ] Error paths have tests (`pytest.raises(..., match=...)`)
