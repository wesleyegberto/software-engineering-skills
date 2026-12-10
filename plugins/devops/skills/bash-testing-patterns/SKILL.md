---
name: bash-testing-patterns
description: Test shell scripts with Bats (bats-core) - structure, run/status/output assertions, setup and teardown, mocking external commands, fixtures, cross-shell compatibility tests, parallel runs and CI integration. Use when writing or reviewing tests for bash or POSIX sh scripts, adding test coverage to CI/CD or deployment scripts, or doing test-driven development of shell utilities.
metadata:
  scope: testing
  version: "2.0.0"
---

# Bats Testing Patterns

Use bats-core (`bats test/`); consider shellspec only when BDD style or built-in mocking is required. Write scripts so they are testable: functions in a sourceable file, `main` guarded by `[[ "${BASH_SOURCE[0]}" == "$0" ]]`.

## Layout

```text
bin/script.sh        # thin main, sources lib
lib/*.sh             # functions under test
test/test_helper.bash
test/*.bats
test/fixtures/
```

## Minimal test

```bash
#!/usr/bin/env bats
load test_helper

setup()    { TEST_DIR=$(mktemp -d); }
teardown() { rm -rf "$TEST_DIR"; }

@test "fails with exit 2 and usage when argument is missing" {
    run "$BATS_TEST_DIRNAME/../bin/script.sh"
    [ "$status" -eq 2 ]
    [[ "$output" == *"Usage:"* ]]
}
```

Prefer `$BATS_TEST_TMPDIR` (auto-cleaned) over hand-made temp dirs on bats-core 1.4+. Use `bats-support`/`bats-assert`/`bats-file` helpers when available (`assert_success`, `assert_output --partial`).

## Gotchas

- `run` captures stdout and stderr together in `$output`; use `run --separate-stderr` (bats 1.5+) to split them (`$stderr`).
- `run` never fails the test; always assert `$status`. A plain command that returns non-zero fails the test (bats runs with `set -e`), but a failing `[[ ]]` as a non-last line may not; use `[ ]` or `assert_*`.
- Each `@test` runs in its own subshell: state does not leak between tests; use `setup_file` for expensive shared setup (variables must be `export`ed).
- Mock external commands by putting a stub on `PATH` (`PATH="$STUB_DIR:$PATH"`) rather than redefining functions when the script calls the binary; use `export -f` for function mocks only when the code runs in a child bash.
- Do not test `set -e` behavior inside `run bash -c` strings you cannot read; test the script file.
- Cross-shell: run the same suite with `sh`/`dash` when the script claims POSIX (see `bash-defensive-patterns`), and `skip` when a shell is not installed.
- Parallel (`bats --jobs N`, needs GNU parallel) requires tests that share no files or ports.

## What to cover

One behaviour per test, named as the behaviour. Cover: success path, each validation error and exit code, missing dependency, unset required variable, dry-run does not change state, idempotent second run, cleanup trap removes temp files, filenames with spaces and newlines.

## Which reference to load

| Need | Reference |
|------|-----------|
| Exit-code, output and file assertions; setup/teardown/setup_file; function, command and variable mocks; fixture files and generated fixtures | `references/assertions-setup-mocking.md` |
| Testing error conditions and dependencies, shell-compatibility tests, parallel execution, shared `test_helper`, GitHub Actions workflow and Makefile integration | `references/advanced-and-ci.md` |

## CI

`shellcheck` then `shfmt -d` then `bats --tap test/`; run on Linux and macOS and (for POSIX scripts) under dash. Details and YAML in `references/advanced-and-ci.md`.
