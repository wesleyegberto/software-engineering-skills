---
description: Generate unit tests for a file, function or class, in the framework and style the project already uses, then run them and show the real output.
argument-hint: "[file | function | class | pasted code]"
---

# Generate Unit Tests

## Target

$ARGUMENTS

If the target is empty, use the files changed in the working tree.

## Process

1. Load the `tests-expert` skill (`Skill`) and follow its unit testing reference. Do not rely on memory for the project's test conventions.
2. Read the target code and find the tests that already exist for it. Detect the test framework, the mocking library, the file location and the naming style from the repository. Write the new tests the same way. Do not introduce a new framework.
3. List the behaviors to test before you write any test: the normal cases, the boundaries (empty, zero, negative, maximum, first and last element), the error paths and the interactions with dependencies.
4. Write the tests. Test observable behavior, not implementation details. Mock only what crosses the boundary of the unit (network, database, clock, file system).
5. Run the tests and show the real output. If a test fails, decide whether the test or the code is wrong. Do not weaken an assertion to make it pass.

## Rules

- One behavior per test. Each test is independent and gives the same result on every run.
- Name each test after the behavior and the condition: `returns an empty list when no item matches the filter`, not `test1` or `works correctly`.
- Use the structure the project already uses (Arrange-Act-Assert or Given-When-Then). Do not mix both.
- Cover the behavior and the error paths that matter. Do not chase a coverage number with tests that assert nothing.
- Never write a test that cannot fail.

## Output

Provide:
1. The test files, with the imports and the setup they need.
2. The list of behaviors covered and the ones left out, with the reason.
3. The command you ran and its real output (tests passed, failed or skipped).
