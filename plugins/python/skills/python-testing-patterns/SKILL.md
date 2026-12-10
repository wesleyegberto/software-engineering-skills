---
name: python-testing-patterns
description: Deep-dive on pytest testing practice for Python - fixture scoping, mocking and patch targets, monkeypatch, async tests, freezegun time control, retry tests, database tests, hypothesis property-based tests, markers, coverage and CI config. Use when writing or fixing Python tests, designing a test suite, mocking external dependencies, testing async code, or configuring pytest/coverage. For a general overview of Python testing within broader Python work, see python-expert.
metadata:
  scope: testing
  version: "2.0.0"
---

# Python Testing Patterns

Opinionated conventions for pytest suites. Basic pytest usage is assumed; the details below are what to decide and what goes wrong.

## When to load which reference

| Need | Load |
|------|------|
| Fixtures (scope, conftest, factories), `unittest.mock`, patch targets, monkeypatch, tmp_path, `pytest.raises` | `references/fixtures-and-mocking.md` |
| Async tests, retry tests, freezegun, database tests, hypothesis, markers, coverage/pytest config, CI | `references/advanced-testing.md` |

## Choosing the kind of test

| Situation | Use |
|-----------|-----|
| Pure logic, no I/O | Unit test, no mocks |
| Your own collaborator (repository, service) | In-memory fake over a mock |
| HTTP, queue, clock, third-party SDK | Mock/patch at the boundary (or `responses`/`respx`) |
| SQL, constraints, locking | Integration test on the real engine, not SQLite stand-in |
| Parsers, serializers, invariants | Property-based (hypothesis) in addition to examples |
| Many inputs, one behaviour | `@pytest.mark.parametrize` with `ids=` |

## Conventions

- Layout: `tests/` mirrors the package; `tests/unit`, `tests/integration`, `tests/e2e`; shared fixtures in `conftest.py`.
- Name: `test_<unit>_<scenario>_<expected>` (`test_create_user_rejects_duplicate_email`).
- Structure: Arrange / Act / Assert; one behaviour per test (several asserts on one outcome are fine).
- Always test the error path: assert the exception type AND message/attributes (`pytest.raises(..., match=...)`).
- Isolation: no shared mutable state, no order dependence, no real network or wall-clock sleeps. Tests must pass in random order (pytest-randomly) and under `pytest -n auto`.
- Markers: register them (`--strict-markers`); `slow` and `integration` must be deselectable.
- Coverage: branch coverage with a floor (`fail_under`), read the missing-lines report; do not chase 100% with assertion-free tests.
- TDD loop: write a failing test that fails for the right reason, make it pass minimally, refactor; run `pytest -x --lf` while iterating.

## Gotchas

- Patch where the name is **used**, not where it is defined.
- Use `autospec=True` / `create_autospec` so mocks fail on wrong signatures; bare `Mock` accepts anything and hides bugs.
- Asserting on mock calls couples tests to implementation; assert on outcomes first.
- Widening fixture scope shares state: session/module fixtures must be read-only or reset per test.
- `autouse` fixtures are hidden coupling; keep them rare and in the narrowest `conftest.py`.
- Async: in strict mode async fixtures need `@pytest_asyncio.fixture`; or set `asyncio_mode = "auto"`.
- Floating point: `pytest.approx`; datetimes: inject a clock or freeze time, never compare to `now()`.
- A flaky test is a bug: fix or quarantine with a marker and a ticket; do not add retries.
- SQLite in-memory passes where Postgres fails (JSON, constraint, locking differences).

## Checklist

- [ ] Each new behaviour and each error path has a test
- [ ] No real network, clock or sleep in unit tests
- [ ] Mocks only at boundaries, with autospec
- [ ] Tests deterministic and order-independent
- [ ] Markers registered; slow/integration deselectable
- [ ] Coverage threshold configured in `pyproject.toml`
- [ ] Test names describe scenario and expectation
