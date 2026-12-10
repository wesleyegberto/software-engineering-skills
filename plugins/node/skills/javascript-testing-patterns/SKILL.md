---
name: javascript-testing-patterns
description: Guide for JavaScript/TypeScript tests with Jest or Vitest, Testing Library and Supertest — choosing the test level, mocking strategy (module mock vs dependency injection vs spy), async and fake-timer gotchas, API and database integration tests, React component/hook tests, fixtures, coverage. Use when writing or fixing JS/TS unit, integration or component tests, setting up Vitest/Jest, mocking modules, debugging flaky or hanging tests, or doing TDD in Node.js and React projects. Also covers Vitest/Jest test conventions (formerly node-tests).
metadata:
  scope: testing
  version: "2.0.0"
---

# JavaScript Testing Patterns

Follow the runner and conventions the project already uses (check `package.json`, existing `*.test.ts`). Prefer Vitest on Vite projects and Jest elsewhere; the APIs are near-identical (`vi` <-> `jest`, table in `references/vitest-gotchas.md`).

## Choose the level

| What you test | Level | Notes |
|---|---|---|
| Pure logic, validators, mappers | Unit, no mocks | Cheapest; table-driven (`it.each`) |
| Service with collaborators | Unit with injected fakes | Prefer constructor injection + fakes over `vi.mock` of modules |
| HTTP endpoint (routing, validation, auth, serialization) | Integration with Supertest against the exported `app` | Real middleware, mocked or containerised DB |
| Repository / SQL | Integration against a real DB (Testcontainers or a dedicated test DB) | Mocking the driver proves nothing about the query |
| React component / hook | Testing Library, user-centric | Query by role/label; assert visible behavior |
| Full user journey in a browser | E2E: `node:playwright-expert`, `frontend:e2e-testing-patterns` | Few, critical paths only |

Test the behavior at the public boundary, not private helpers or call counts of internal functions.

## Mocking decision

1. Can the dependency be passed in? Inject a fake/stub (clearest, no hoisting traps).
2. Third-party or module-level import (HTTP client, `fs`, `next/navigation`)? `vi.mock` at module level; values used in the factory need `vi.hoisted()`.
3. Need to observe or stub one method of a real object? `vi.spyOn` and restore it.
4. Network in component tests? Mock at the HTTP layer (MSW) rather than each function.
5. Time, randomness, UUIDs: inject a clock/generator or use fake timers; never assert on real wall-clock time.

Reset mocks between tests (`restoreAllMocks`/`clearAllMocks` in `afterEach` or via config `restoreMocks: true`) so tests stay order-independent.

## Rules that prevent flaky tests

- Each test builds its own data (factory/builder) and cleans up; no shared mutable state, no dependence on order.
- Never `sleep`; await the condition (`waitFor`, `findBy*`, awaiting the promise).
- `vi.useFakeTimers()` breaks `userEvent` and `waitFor` unless configured (`advanceTimers`); always restore real timers in `afterEach`.
- Assert rejected promises with `await expect(p).rejects.toThrow(...)`; a bare `try/catch` passes silently when nothing throws.
- Cover error paths and edge cases (empty, null, boundary, duplicate, unauthorized), not only the happy path.
- Snapshots only for small, stable output; large snapshots get rubber-stamped.
- Coverage is a floor (e.g. 80% lines/branches in config), not the goal; check that critical branches are asserted, not just executed.
- One logical behavior per test; name it `does X when Y`; AAA layout (arrange / act / assert).

## References (load on demand)

| Task | File |
|---|---|
| Jest/Vitest config, coverage thresholds, setup files | `references/framework-setup.md` |
| Pure functions, classes, async, module mocks, DI, spies | `references/unit-and-mocking.md` |
| Supertest API tests, DB repository tests | `references/integration-tests.md` |
| React components and hooks | `references/react-testing-library.md` |
| Factories, fixtures, snapshots | `references/fixtures-and-snapshots.md` |
| Hoisting, deferred promises, fake timers, Jest<->Vitest table | `references/vitest-gotchas.md` |

Run once in CI mode (`CI=true npm test`, `vitest run`) when verifying; watch mode never exits.
