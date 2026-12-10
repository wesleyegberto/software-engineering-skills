---
name: e2e-testing-patterns
description: Decide what to cover with end-to-end tests and build reliable, fast, non-flaky E2E suites for web apps with Playwright or Cypress - test scope, selector strategy, auth and data setup, network mocking, waiting, visual regression, accessibility checks, CI sharding and flaky-test debugging. Use when implementing E2E tests, deciding unit vs integration vs E2E, debugging flaky tests, or setting E2E standards. For Playwright implementation depth use playwright-expert.
metadata:
  scope: testing
  version: "2.0.0"
---

# E2E Testing Patterns

Framework-neutral standards for UI end-to-end tests. Use the framework already in the repo (`playwright.config.*` or `cypress.config.*`). Playwright specifics (page objects, fixtures, reporters, API mocking, flaky debugging) live in `node:playwright-expert` (`Skill`); Cypress specifics in `references/cypress.md`.

## What belongs in E2E

| Test in E2E | Test lower (unit/integration/contract) |
|-------------|----------------------------------------|
| Critical journeys (sign-up, login, checkout, the money path) | Business rules, calculations, validation edge cases |
| Multi-step flows and real integration seams (auth, payments sandbox, redirects) | API contracts and error mapping |
| Browser-only behavior (focus, navigation, uploads, drag-and-drop) | Component rendering variants (component tests) |
| Smoke across supported browsers/viewports | Every permutation of inputs |

Keep the suite small and deterministic: dozens of journeys, not hundreds of permutations. Each E2E test needs a reason a lower level cannot provide.

## Rules

1. **Selectors by user-facing contract**: role + accessible name, label, text; `data-testid` only when none exists. Never CSS classes or `nth-child`. Role-based locators double as an accessibility smoke test.
2. **No fixed sleeps.** Wait on conditions: web-first assertions (`expect(locator).toBeVisible()`), `waitForResponse`/`waitForURL`, Cypress aliases. `networkidle` is a last resort (flaky with polling/analytics).
3. **Independent tests**: each test creates its own data (API/DB seed, unique ids) and does not depend on order; run in parallel by default.
4. **Authenticate once**: log in through the UI in one spec, reuse the session elsewhere (Playwright `storageState` in a setup project; Cypress `cy.session`). Seed data via API, not clicks.
5. **Mock only what you cannot control**: third parties, payment/SMS/email, time-dependent or failure paths (500, timeout, slow network). Keep the happy path against the real backend (or a contract-tested test environment).
6. **Determinism**: freeze/mocked clock for time-based UI, fixed locale/timezone, disabled animations (`prefers-reduced-motion` or CSS override), seeded random data.
7. **Assert outcomes users see** (message, URL, persisted state after reload), not implementation details; one logical scenario per test, with `test.step` for readable reports.
8. **Failure artifacts**: trace/screenshot/video on first retry only; upload from CI.

## Accessibility in E2E

Add an axe scan at the end of key flows and in key states (modal open, error shown), not only on page load:

```ts
import AxeBuilder from '@axe-core/playwright'
const results = await new AxeBuilder({ page }).include('form').exclude('#third-party-widget').analyze()
expect(results.violations).toEqual([])
```

Automation does not replace the audit: see `wcag-audit-patterns`.

## Visual regression

Use sparingly: component- or region-level `toHaveScreenshot` with `maxDiffPixels`/threshold, masked dynamic regions (dates, avatars, ads), one OS/browser in CI that matches the baseline generation environment (baselines from a different OS fail). Update baselines deliberately in their own commit and review the images.

## CI

- Shard (`--shard=i/N`) and run workers in parallel; retries 1-2 in CI only (a retry-passing test is a flaky test to fix, track it).
- Run against a production-like build, not the dev server; health-check the app before starting.
- Run a fast smoke subset on every PR, the full suite on merge/nightly; cross-browser on the full run.

## Debugging a failing or flaky test

1. Reproduce: headed/`--debug`/UI mode, `--repeat-each=20` to measure flakiness.
2. Open the trace (Playwright trace viewer, Cypress screenshots/video) and find the first divergence.
3. Usual causes: asserting before the app settles (missing wait on the right signal), shared state/data between tests, animation or time dependence, selector matching multiple elements, backend race, environment differences.
4. Fix the cause; do not raise timeouts or add retries as the fix. Quarantine with a tracked ticket only if the fix is not immediate.

## Pitfalls

Over-testing edge cases in E2E; coupled tests; UI-driven setup/cleanup; asserting on CSS classes; shared accounts across parallel workers; ignoring flaky tests until the suite is untrusted.
