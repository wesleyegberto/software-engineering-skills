---
name: java-spring-boot-verification-loop
description: "Verification loop for Spring Boot projects: build, static analysis, tests with coverage, security scans, and diff review before release or PR."
metadata:
  scope: testing
  version: "1.0.0"
  related-skills: java-spring-boot-expert, java-feature-development, java-tools, java-verification-suite
---

# Spring Boot Verification Loop

Run before PRs, after major changes, and pre-deploy.

## When to Activate

- Before opening a pull request for a Spring Boot service
- After major refactoring or dependency upgrades
- Pre-deployment verification for staging or production
- Running full build → lint → test → security scan pipeline
- Validating test coverage meets thresholds

## Run Phases 1–4 with the script

`scripts/verify.sh` (in this skill's base directory) runs Phases 1–4 (including a heuristic secrets scan of `src/` that ignores `src/test` and `${VAR}` placeholders) and reads their real results: it picks `./mvnw`, `mvn`, `./gradlew` or `gradle`, runs static analysis only for the plugins the build declares, takes test counts from the JUnit XML reports and line coverage from the JaCoCo CSV, and records each gate as PASS, FAIL, NOT CONFIGURED, NOT INSTALLED or FINDINGS, with the tail of every failing log:

```bash
bash <skill base dir>/scripts/verify.sh --stack java --out verification.md   # add --security to force Dependency-Check
```

Exit code 1 means a blocking gate failed. Use the commands below only to re-run one phase by hand or where the script cannot run. The diff review (Phase 6) and the git-history secrets scan (`git secrets`) are not in the script: do them yourself and add them to the report. Treat `secrets` findings as candidates to check, not as proof.

If the `test` gate fails, re-run only the failing tests with the `java-test-log` skill to get each failure's message and trimmed stack trace, instead of reading the log tail.

## Phase 1: Build

```bash
mvn -T 4 clean verify -DskipTests
# or
./gradlew clean assemble -x test
```

If build fails, stop and fix.

## Phase 2: Static Analysis

Maven (common plugins):
```bash
mvn -T 4 spotbugs:check pmd:check checkstyle:check
```

Gradle (if configured):
```bash
./gradlew checkstyleMain pmdMain spotbugsMain
```

## Phase 3: Tests + Coverage

When re-running tests by hand, use the `java-test-log` skill (`scripts/test_summary.py`) instead of raw `mvn test` / `gradle test`: it prints a one-line result and only expands the failures.

```bash
mvn -T 4 test
mvn jacoco:report   # informational: look for untested branches of real logic, no threshold
# or
./gradlew test jacocoTestReport
```

Report:
- Total tests, passed/failed
- Coverage % (lines/branches)

Test patterns (unit, `@WebMvcTest`, Testcontainers) live in the `java-spring-boot-testing` skill.

## Phase 4: Security Scan

```bash
# Dependency CVEs
mvn org.owasp:dependency-check-maven:check
# or
./gradlew dependencyCheckAnalyze

# Secrets in source
grep -rn "password\s*=\s*\"" src/ --include="*.java" --include="*.yml" --include="*.properties"
grep -rn "sk-\|api_key\|secret" src/ --include="*.java" --include="*.yml"

# Secrets (git history)
git secrets --scan  # if configured
```

### Common Security Findings

```
# Check for System.out.println (use logger instead)
grep -rn "System\.out\.print" src/main/ --include="*.java"

# Check for raw exception messages in responses
grep -rn "e\.getMessage()" src/main/ --include="*.java"

# Check for wildcard CORS
grep -rn "allowedOrigins.*\*" src/main/ --include="*.java"
```

## Phase 5: Lint/Format (optional gate)

```bash
mvn spotless:apply   # if using Spotless plugin
./gradlew spotlessApply
```

## Phase 6: Diff Review

```bash
git diff --stat
git diff
```

Checklist:
- No debugging logs left (`System.out`, `log.debug` without guards)
- Meaningful errors and HTTP statuses
- Transactions and validation present where needed
- Config changes documented

## When a phase fails

**Never weaken a check to make it pass.** When a test, lint rule, type check, coverage threshold or gate fails, fix the cause in the code. Do not edit a test to fit a wrong result or loosen an assertion; skip or delete a test (`@Disabled`, `xfail`, `.skip`); add a suppression (`eslint-disable`, `@ts-ignore`, `# noqa`, `@SuppressWarnings`); lower a threshold or narrow what a check covers; or bypass a gate (`-DskipTests`, `--no-verify`). Change a test only when the expected behavior itself changed. If the rule is wrong or the check cannot apply, stop and report it as a blocker with the evidence: the user decides.

## Output Template

```
VERIFICATION REPORT
===================
Build:     [PASS/FAIL]
Static:    [PASS/FAIL] (spotbugs/pmd/checkstyle)
Tests:     [PASS/FAIL] (X/Y passed, Z% coverage)
Security:  [PASS/FAIL] (CVE findings: N)
Diff:      [X files changed]

Overall:   [READY / NOT READY]

Issues to Fix:
1. ...
2. ...
```

## Continuous Mode

- Re-run phases on significant changes or every 30–60 minutes in long sessions
- Keep a short loop: `mvn -T 4 test` + spotbugs for quick feedback

**Remember**: Fast feedback beats late surprises. Keep the gate strict—treat warnings as defects in production systems.
