---
name: java-test-log
description: >
  Run Java tests (Maven or Gradle) and read only the result instead of the raw build log.
  Writes the full output to a file, prints a one-line summary when everything passes, and
  pulls the failure details (message, trimmed stack trace, captured output) only for tests
  that fail. Use whenever you need to run or re-run tests in a Java/Spring Boot project,
  check whether tests pass, or investigate a test failure — instead of running `mvn test`
  or `gradle test` directly and reading its output.
metadata:
  author: "Wesley Egberto"
  scope: testing
  version: "1.0.0"
  related-skills: java-feature-development, java-verification-suite
---

# Java Test Log

`mvn test` and `gradle test` print thousands of lines (Spring banners, SQL, debug logs) that the model does not need. This skill runs the build with its output redirected to a file and reads the structured JUnit XML reports (surefire/failsafe/Gradle) instead.

## Run

```bash
python3 <skill base dir>/scripts/test_summary.py [--root DIR] [-- <extra build args>]
```

Examples:

```bash
# all tests
python3 <skill base dir>/scripts/test_summary.py
# one class / method (Maven)
python3 <skill base dir>/scripts/test_summary.py -- -Dtest=OrderServiceTest#shouldReject
# one class (Gradle)
python3 <skill base dir>/scripts/test_summary.py -- --tests '*OrderServiceTest'
# a module of a multi-module build
python3 <skill base dir>/scripts/test_summary.py -- -pl orders -am
# summarize reports already on disk without running anything
python3 <skill base dir>/scripts/test_summary.py --no-run
```

The tool is picked from the project: `mvnw`/`mvn` when there is a `pom.xml`, `gradlew`/`gradle` when there is a `build.gradle(.kts)`. Exit code is the build's.

## What you get

| Situation | Output |
|-----------|--------|
| All green | `OK: 123 tests, 0 failures, 0 errors, 4 skipped (12.3s, maven) \| full log: <path>` |
| Failing tests | `FAILED: ...` summary, then per failed test: `Class#method`, message, stack trace without framework frames, last lines of its captured stdout/stderr |
| Build broke before tests (compile, dependency) | `BUILD FAILED before tests ran` and the `[ERROR]` / `What went wrong` lines |
| No tests found | `NO TESTS found` |

## Workflow

1. Run the script. If the first line starts with `OK`, stop — do not open the log.
2. On `FAILED`, work from the printed failures. Fix, then re-run **only the failing tests** (`-Dtest=` / `--tests`), then the full suite once at the end.
3. If the printed context is not enough (the root cause is earlier in the run, e.g. a context startup error), search the full log file path printed in the first line — `Grep` for the test class name or `Caused by`, or read a bounded range. Never `cat` the whole log.
4. Tune the volume with `--max-failures N` (default 10), `--max-frames N` (default 6) and `--max-output-lines N` (default 15) only when the defaults hide what you need.

## Notes

- Only reports newer than the start of the run are read, so stale reports from earlier runs are never mixed in.
- The log lands in `target/` (Maven) or `build/` (Gradle), already ignored by VCS in standard projects; override with `--log-dir`.
- Requires `python3`. The script uses only the standard library.
- For the full build → static analysis → coverage → security pipeline use `java-spring-boot-verification-loop`; this skill is only for running tests and reading their result.
