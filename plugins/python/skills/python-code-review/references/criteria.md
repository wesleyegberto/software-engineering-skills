# Python Review Criteria

Single source of the review criteria of `python-code-review`. Criteria-only callers (e.g.
`workflow:workflow-verify`): apply them to the diff the caller gives and report in the caller's
format; the skill's process, tool runs and report format do not apply. Severity names map one to
one (CRITICAL → critical, HIGH → high, MEDIUM → medium, LOW → low).

Do not flag patterns that are correct for the project's Python version and framework
(`pyproject.toml` / `requires-python`). Report only what you can point to in the diff and fix
concretely; group repeated occurrences into one finding with the list of locations. Formatting
and import order belong to the linter, not to the review.

## CRITICAL — Security
- **Injection:** SQL built with f-strings, `%` or `+` (use bind parameters / the ORM); user input in `subprocess` with `shell=True`, `os.system`, `eval`, `exec`.
- **Unsafe deserialization:** `pickle`/`shelve`/`marshal` on untrusted data; `yaml.load` without `SafeLoader`.
- **Path traversal:** user input in `open()`, `Path(...)` or `send_file` without resolving and checking the base directory.
- **SSRF:** user-controlled URLs passed to `requests`/`httpx` without an allowlist.
- **Secrets:** keys, passwords or tokens in code or committed config; secrets or PII in logs or error responses.
- **Missing authorization:** a new route or view with no auth dependency/decorator, or object ownership not checked.
- **Weak crypto:** `random` for tokens (use `secrets`), MD5/SHA1 for passwords, `verify=False` on TLS.

## CRITICAL — Error handling
- **Bare `except:`** or `except Exception` that swallows the error (no re-raise, no handling, no logging).
- **Lost cause:** `raise NewError(str(e))` instead of `raise NewError(...) from e`.
- **Internal details** (tracebacks, SQL) returned to clients.

## HIGH — Correctness
- **Mutable default arguments** (`def f(items=[])`) and mutable class attributes shared between instances.
- **Unclosed resources:** files, connections, sessions or locks not managed by `with` / `async with`.
- **Async misuse:** blocking calls (`requests`, `time.sleep`, sync DB drivers, heavy CPU) inside `async def`; a missing `await`; fire-and-forget tasks whose reference is dropped.
- **Wrong comparisons:** `is` with literals, `==` with `None`, truthiness checks that reject valid `0`/`""`.
- **Timezone-naive datetimes** mixed with aware ones; `datetime.utcnow()` stored as local time.
- **Wrong HTTP status** or missing response model/schema on a new endpoint.

## HIGH — Data and ORM
- **N+1 queries:** lazy relationships accessed in a loop (Django: `select_related`/`prefetch_related`; SQLAlchemy: `selectinload`/`joinedload`).
- **Unbounded queries:** list endpoints without pagination; `.all()` on large tables.
- **Multi-step writes without a transaction** (`transaction.atomic()`, `session.begin()`).
- **Model change without a migration** (Alembic, Django), or a migration that is not backward compatible.
- **Request data not validated** with the project's validation layer (Pydantic, DRF serializers, marshmallow).

## MEDIUM — Concurrency and state
- **Module-level mutable state** shared across requests, threads or workers.
- **Check-then-act** on shared state without a lock or an atomic database operation.
- **Retries without backoff**, external calls without a timeout (`requests`/`httpx` default to none).

## MEDIUM — Typing and design
- **Missing type hints on public functions** of the change, or `Any` hiding a real type.
- **`type(x) == T`** instead of `isinstance`; catching broad exceptions where a specific one exists.
- **`print`** instead of the project's logger; f-strings evaluated in disabled log calls on hot paths.
- **Business logic in views/routers**, or database access outside the repository/service layer the project uses.

## MEDIUM — Tests
- **Scenario not tested** at the level it needs (validation errors, authorization, not found, boundaries that change the outcome). Do not ask for tests of trivial code.
- **Assertions that cannot fail**, `time.sleep` in tests, mocks of the project's own services instead of a real collaborator or fake.
- **Over-testing:** the same flow at several layers, tests of plain dataclasses/schemas, oversized `parametrize` tables over a simple rule.

## LOW
- Magic numbers or strings that deserve a named constant; unclear names; loops a comprehension would make clearer.
