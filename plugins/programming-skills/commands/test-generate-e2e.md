---
description: Generate end-to-end tests for a user journey or feature, in the E2E framework the project already uses, then run them and show the real output.
argument-hint: "[feature | user journey | URL | route]"
---

# Generate End-to-End Tests

## Target

$ARGUMENTS

If the target is empty, use the feature changed in the working tree.

## Process

1. Load the `tests-expert` skill (`Skill`) and follow its E2E references. If the project uses Playwright, also load the `playwright-expert` skill (`Skill`). Do not rely on memory for the project's test conventions.
2. Detect the E2E framework, the config, the folder, the fixtures and the page objects the project already has (Playwright, Cypress, Selenium, Appium, Detox or an API client). Write the new tests the same way. Do not introduce a new framework.
3. Read the feature and describe the journeys before you write any test: the main path, the alternative paths, the error paths and the access rules. Test the journeys a user would notice if they broke, not every combination.
4. Write the tests. Select elements by role, label or `data-testid`, not by CSS class or position. Wait for a condition (an element, a response, a URL), never for a fixed time. Set up and clean up the test data through the API or the fixtures, not through the UI.
5. Run the tests and show the real output. A test that passes once is not proof: run a new test at least twice. If a test fails, decide whether the test or the application is wrong. Do not weaken an assertion to make it pass.

## What to cover

- **Critical journeys:** sign up and sign in, the core business flow, checkout or submit, and the retrieval of what was saved.
- **Access:** an authorized user, an unauthorized user and an expired session.
- **Forms and validation:** valid data, invalid data, required fields and the messages the user sees.
- **Failures:** a network error, a server error and an empty result.
- **Platforms:** the browsers and viewports the project supports. Do not add the ones it does not.

## Rules

- Each test is independent, creates its own data and can run in any order and in parallel.
- Use a page object or a helper only when two or more tests share the same steps.
- Assert what the user sees or gets (text, URL, status, saved data), not the internal state.
- Keep the suite fast: use the API to reach a state, and the UI only for the journey under test.
- Never write a test that cannot fail.

## Output

Provide:
1. The test files, with the fixtures, page objects and configuration they need.
2. The list of journeys covered and the ones left out, with the reason.
3. The command you ran and its real output (tests passed, failed or skipped, and the number of runs).
