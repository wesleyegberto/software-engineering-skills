---
name: playwright-expert
description: "Use when writing E2E tests with Playwright, setting up test infrastructure, or debugging flaky browser tests. Invoke to write test scripts, create page objects, configure test fixtures, set up reporters, add CI integration, implement API mocking, or perform visual regression testing. Trigger terms: Playwright, E2E test, end-to-end, browser testing, automation, UI testing, visual testing, Page Object Model, test flakiness."
license: MIT
metadata:
  author: https://github.com/Jeffallan
  version: "1.1.0"
  domain: quality
  triggers: Playwright, E2E test, end-to-end, browser testing, automation, UI testing, visual testing
  role: specialist
  scope: testing
  output-format: code
  related-skills: tests-expert, react-expert
---

# Playwright Expert

Browser E2E with Playwright. Keep E2E tests few and focused on critical user journeys; push logic coverage down to unit/integration tests (`node:javascript-testing-patterns`). Framework-neutral E2E strategy (test pyramid, CI sharding, data isolation) is in `frontend:e2e-testing-patterns`; this skill holds the Playwright-specific details.

## Workflow

1. Identify the user flow and its observable outcome; reuse the project's existing `playwright.config.ts`, fixtures and page objects before creating new ones.
2. Set up: config, `baseURL`, `webServer`, auth via `storageState` (log in once in a setup project, not in every test).
3. Write tests with role/label locators, page objects for repeated flows, web-first assertions.
4. Debug: run -> open the trace -> fix the cause -> `npx playwright test --repeat-each=10` to prove stability.
5. Integrate in CI: retries only in CI, traces `on-first-retry`, upload the report and traces as artifacts.

## Reference guide

| Topic | Reference | Load when |
|-------|-----------|-----------|
| Selectors | `references/selectors-locators.md` | Writing locators, locator priority |
| Page objects, fixtures | `references/page-object-model.md` | POM structure, custom fixtures |
| API mocking | `references/api-mocking.md` | `page.route`, mocking/HAR, API-level setup |
| Configuration | `references/configuration.md` | `playwright.config.ts`, projects, reporters, CI |
| Flaky tests | `references/debugging-flaky.md` | Trace viewer, timing and isolation problems |

## Rules

Do
- Locator priority: `getByRole` -> `getByLabel` / `getByText` / `getByPlaceholder` -> `getByTestId` -> CSS as last resort.
- Rely on auto-waiting and web-first assertions (`await expect(locator).toBeVisible()`, `toHaveURL`, `toHaveText`) which retry; they replace manual waits.
- Keep tests independent: own data per test, no shared state or ordering; run fully parallel.
- Set up state through the API/`storageState`, not through the UI, unless the UI path is what is being tested.
- Enable `trace: 'on-first-retry'`, `screenshot: 'only-on-failure'`.
- Visual regression (`toHaveScreenshot`): fixed viewport, disable animations, mask dynamic regions, generate baselines in the same OS/browser image as CI (Docker).

Do not
- `page.waitForTimeout()`; wait for a state, URL, response (`waitForResponse`) or locator instead.
- Plain boolean asserts that do not retry (`expect(await el.isVisible()).toBe(true)`); use the web-first form.
- CSS class or XPath selectors tied to styling; `first()`/`nth()` without a stated reason.
- Share state between tests or depend on test order; leave `test.only` committed; ignore a flaky test (quarantine with an issue, then fix).

## Output

Page object classes, spec files with meaningful assertions, fixtures if needed, and config recommendations for the project's CI.
