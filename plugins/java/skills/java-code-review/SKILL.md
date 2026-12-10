---
name: java-code-review
description: Code review for Java and Spring Boot changes — security, error handling, Spring/JPA architecture, concurrency, tests and event-driven workflows, with severity levels, a fixed report format and approval criteria. Use when the user says "review code", "check this PR", "code review", or before merging Java changes. This is the single source of review criteria for the java-reviewer agent and for the review step of java-feature-development.
metadata:
  scope: review
  version: "2.1.0"
  related-skills: java-feature-development
---

# Java Code Review

> **Called by another skill or a headless run for its criteria only** (e.g. `workflow:workflow-verify`): read `references/criteria.md` and apply it to the diff the caller gives, in the caller's output format. Stop reading this file here.

Report findings only — do not refactor or rewrite the code under review.

## Process

1. **Scope.** Review the change, not the whole file: `git diff -- '*.java'` (or the PR/branch diff). Skip generated code and test fixtures.
2. **Baseline.** Read `pom.xml` / `build.gradle*` for the Spring Boot version, Java version and build tool. Do not flag patterns that are correct for that baseline (e.g., `@MockBean` is fine on Boot 3.3, wrong on 3.4+/4).
3. **Build signal.** If the build tool is available, run `./mvnw -q verify` or `./gradlew check` and include failures as findings. To run only the tests and read just their result, use `java-test-log`. Use `java-spring-boot-verification-loop` for the full gate.
4. **Check the change against the criteria** (`references/criteria.md`), top severity first.
5. **Report** in the format below.

Report only what you can point to in the diff and fix concretely. If you are not confident, say so in the finding rather than inflating its severity. Group repeated occurrences into one finding with the list of locations.

## Criteria

Load `references/criteria.md` (the full list, by severity: security, error handling, Spring architecture, JPA/database, concurrency, tests, event-driven workflows). Apply `java-spring-boot-security` for security details and `java-spring-boot-expert` (`references/data.md`) for JPA details.

If a CRITICAL security issue is found, stop and escalate to `security-auditor`.

## Severity and approval

| Severity | Criteria |
|----------|----------|
| **Critical** | Security vulnerability, data loss risk, production crash |
| **High** | Bug likely, significant performance issue, broken API contract |
| **Medium** | Maintainability or robustness issue, missing best practice |
| **Low** | Style, minor optimization, suggestion |

- **Approved:** no Critical or High findings.
- **Approved with minor fixes:** Medium or Low findings only.
- **Requires changes:** any Critical or High finding.

Before approving, run `java-spring-boot-verification-loop`.

## Report format

```markdown
## Code Review: <feature or PR>

**Assessment:** Approved | Approved with minor fixes | Requires changes

### Findings
- **Severity:** High
  **File:** `src/main/java/com/example/OrderService.java:87`
  **Finding:** `@Transactional` missing on a method that performs two writes.
  **Fix:** Annotate the method so both repository calls commit atomically.

### Positive notes
- <optional, only if specific and useful>
```
