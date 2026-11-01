---
name: java-code-review
description: Code review for Java and Spring Boot changes — security, error handling, Spring/JPA architecture, concurrency, tests and event-driven workflows, with severity levels, a fixed report format and approval criteria. Use when the user says "review code", "check this PR", "code review", or before merging Java changes. This is the single source of review criteria for the java-reviewer agent and for the review step of java-feature-development.
metadata:
  scope: review
  version: "2.0.0"
---

# Java Code Review

Report findings only — do not refactor or rewrite the code under review.

## Process

1. **Scope.** Review the change, not the whole file: `git diff -- '*.java'` (or the PR/branch diff). Skip generated code and test fixtures.
2. **Baseline.** Read `pom.xml` / `build.gradle*` for the Spring Boot version, Java version and build tool. Do not flag patterns that are correct for that baseline (e.g., `@MockBean` is fine on Boot 3.3, wrong on 3.4+/4).
3. **Build signal.** If the build tool is available, run `./mvnw -q verify` or `./gradlew check` and include failures as findings. Use `java-spring-boot-verification-loop` for the full gate.
4. **Check the change against the criteria below**, top severity first.
5. **Report** in the format below.

Report only what you can point to in the diff and fix concretely. If you are not confident, say so in the finding rather than inflating its severity. Group repeated occurrences into one finding with the list of locations.

## Criteria

Apply `java-spring-boot-security` for security details and `java-spring-boot-expert` (`references/data.md`) for JPA details.

### CRITICAL — Security
- **SQL injection:** string concatenation in `@Query`, `JdbcTemplate` or `EntityManager` queries — require bind parameters.
- **Command / code injection:** user input reaching `ProcessBuilder`, `Runtime.exec()` or `ScriptEngine.eval()`.
- **Path traversal:** user input in `new File(...)`, `Paths.get(...)` or streams without canonical-path validation.
- **Hardcoded secrets:** keys, passwords, tokens in source or committed config.
- **Sensitive data in logs or responses:** passwords, tokens, PII, full stack traces or internal messages returned to clients.
- **Missing validation:** `@RequestBody` without `@Valid`; DTOs without constraints.
- **Missing authorization:** new endpoint with no auth rule, or object-level access (ownership) not checked.
- **CSRF disabled without justification:** acceptable only for stateless REST controllers using a Bearer token; the reason must be documented.

If a CRITICAL security issue is found, stop and escalate to `security-auditor`.

### CRITICAL — Error handling
- **Swallowed exceptions:** empty `catch`, or a `catch` that neither logs, rethrows nor handles.
- **Lost cause:** `throw new X(e.getMessage())` instead of chaining the original exception.
- **`Optional.get()`** without a presence check — use `orElseThrow`.
- **Scattered handling:** exception mapping inside controllers instead of one `@RestControllerAdvice`.
- **Wrong HTTP status:** `200` with a null body instead of `404`; missing `201` on creation; `500` for client errors.

### HIGH — Spring architecture
- **Business logic in controllers**, or repositories called directly from controllers.
- **Field injection** (`@Autowired` on fields) — constructor injection is required.
- **`@Transactional` pitfalls:** on the wrong layer; self-invocation (a call within the same class bypasses the proxy); `private`/`final` methods; checked exceptions do not roll back by default; missing on multi-step writes; missing `readOnly = true` on read-only service methods.
- **Entity exposed in an API response** — use a DTO or record.
- **Config hardcoded** (URLs, timeouts, limits) instead of `@ConfigurationProperties`.

### HIGH — JPA / database
- **N+1 queries:** `FetchType.EAGER` on collections, or lazy access in a loop — use `JOIN FETCH`, `@EntityGraph` or a projection.
- **Lazy loading outside a transaction** (e.g., while mapping to a DTO in the controller).
- **Unbounded collection endpoints:** `List<T>` returned without `Pageable`.
- **`@Query` that mutates** without `@Modifying` (and a transaction).
- **Dangerous cascade:** `CascadeType.ALL` / `REMOVE` or `orphanRemoval = true` — confirm it is deliberate.
- **Schema change without a migration** (Flyway/Liquibase), or a migration that is not additive/backward compatible.
- **Missing index** for new query predicates and foreign keys.

### MEDIUM — Concurrency and state
- **Mutable fields in singleton beans** (`@Service`, `@Component`) — race condition.
- **Unbounded `@Async`:** default executor, or no custom `Executor`; MDC/security context not propagated to async threads.
- **Blocking `@Scheduled`** methods that hold the scheduler thread; non-idempotent scheduled/consumer logic.
- **Check-then-act** on shared state without atomicity.
- **Blocking calls inside reactive pipelines** (WebFlux).

### MEDIUM — Tests
- **Wrong test type:** `@SpringBootTest` where `@WebMvcTest` / `@DataJpaTest` / a plain Mockito test is enough.
- **H2 instead of the real database** for repository tests — prefer Testcontainers (see `java-spring-boot-testing`).
- **`Thread.sleep()`** in tests — use Awaitility.
- **Missing cases for real business rules:** validation errors (400), authorization (401/403), not found (404), boundaries that change the outcome. Do not ask for tests of trivial code.
- **Assertions that cannot fail,** or tests with no assertion on the behavior they are named after.
- **Over-testing (flag for removal, same weight as missing tests):**
  - Mocks of the project's own repositories/policies/services/notifiers ending in `verify(...)` — tests wiring, not behavior; replace with an integration test.
  - Same flow tested at several layers (unit + service + controller + worker).
  - `@ParameterizedTest` with more than ~8 rows or combined sources (cartesian product) over a simple rule.
  - Tests of getters, records, DTOs, entities without logic, plain mapping/JSON round trips, config classes, or test doubles/fakes.
  - Multiple test classes for one production class (`*FailureTest`, `*EdgeCaseTest`).
  - New test infrastructure duplicating an existing `Abstract*IT`, fake, or Testcontainers setup.

### MEDIUM — Workflow / event-driven code (payments, messaging)
- **Idempotency key checked after** the state mutation instead of before.
- **Illegal state transitions** with no guard (e.g., `CANCELLED → PROCESSING`).
- **Non-atomic compensation** that can partially succeed.
- **Retry without jitter** (thundering herd); **no dead-letter handling or alerting** for failed events.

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
