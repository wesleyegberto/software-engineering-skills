---
name: java-verification-suite
description: "Diagnose Java projects across Spring Boot, Quarkus, Jakarta EE, and plain Java, select pragmatic verification tools (Testcontainers, MockMvc/REST Assured, ArchUnit, jqwik, JUnit 5, optional NullAway), set up missing dependencies, write tests using real objects (never mocking entities or DTOs), and run deterministic gap audits. Use when implementing Java features with tests, running the verify step in an agentic loop after code changes, reviewing a Java project/module/PR for test quality and gaps, or adding ArchUnit/jqwik/Testcontainers/NullAway."
metadata:
  scope: testing
  version: "1.0.0"
  related-skills: java-spring-boot-testing, java-spring-boot-verification-loop, java-feature-development, java-test-log
---

# java-verification-suite

Pragmatic verification workflow for Java (**Spring Boot, Quarkus, Jakarta EE, and plain Java**, using Maven or Gradle) that pairs lightweight architectural and type guardrails with real-database integration tests for simple flows and property-based unit tests for complex business rules.

## When to Use

- Writing tests for Java endpoints/resources, services/EJBs/beans, repositories/DAOs, DTOs, mappers, or domain logic
- Setting up Testcontainers, MockMvc, REST Assured, ArchUnit, jqwik, JaCoCo, or optional NullAway
- Verifying invariants in financial, billing, pricing, credit, or state-machine rules
- Auditing a Java module or PR to find test gaps, missing error cases, or unsafe mocks
- Running the `verify` step in an agentic loop after implementing a feature or change

Do not use for pure conceptual Java questions, documentation-only edits, or refactoring with no verification goal.

## Core Principles

- **`java-spring-boot-testing` decides the strategy when it is available.** Its `references/test-strategy.md` sets what to test, at which layer and how many tests (the fewest that catch a real regression; coverage is a report, not a target). This skill adds what that one does not cover: ArchUnit guardrails, jqwik properties, optional NullAway and the test-gap audit. Where the two differ on how many tests to write, follow `test-strategy.md`.
- **Run tests through `java-test-log`**, not raw `mvn test` or `./gradlew test`, so the build log stays out of the context.

- **Test plumbing with integration, logic with unit + properties.** Use real-DB integration tests for `Endpoint/Resource -> Service/Bean -> Repository/DAO` flows (validation, JSON conversion, JPA/SQL). Use fast in-memory `JUnit 5` + `jqwik` for complex math, discounts, or state transitions.
- **Never combine `jqwik` with container/framework-booting tests.** Keep property tests pure and in-memory (no `@SpringBootTest`, `@QuarkusTest`, Arquillian, or Testcontainers).
- **Always build real objects in tests.** Never use `mock()`, `@Mock`, `@MockBean`, or `@InjectMock` on `@Entity`, DTOs, `record`s, or Value Objects. Construct full, valid instances via the code's own constructors, builders, static factory methods, or test data builders in `src/test`. For error scenarios, start from a valid object and mutate only the violating field.
- **Run deterministic scripts first.** Offload project detection and static test-gap scanning to `scripts/detect_project.sh` and `scripts/audit_test_gaps.py` before reasoning.

## Workflow (5 Phases)

### Phase 1: Deterministic Project Diagnosis

Run the detection script against the target repository root:

```bash
bash scripts/detect_project.sh <project_root>
```

The script reports: `framework` (`spring-boot`, `quarkus`, `jakarta-ee`, or `plain-java`), `build_tool` (`maven`/`gradle`/`gradle-kts`), Java version, installed verification dependencies, Docker availability, package layout, and existing test builders/fixtures.

### Phase 2: Select Test Strategy

Consult `references/decision-matrix.md` and state the chosen test mix and brief rationale before writing code. Load only the matching stack reference for the detected framework:

- Spring Boot: `references/stack-spring-boot.md`
- Quarkus: `references/stack-quarkus.md`
- Jakarta EE: `references/stack-jakarta-ee.md`
- Plain Java: use `JUnit 5`, `jqwik`, `ArchUnit`, and optional `NullAway` directly

### Phase 3: Conditional Tool Setup

Only modify build files when a chosen tool is missing from the Phase 1 output. **Ask for explicit confirmation before any change to `pom.xml`, `build.gradle*` or another build file**: show the dependencies and plugins you would add, and wait for the answer. When no one can answer (a subagent) and the prompt does not say otherwise, do not edit the build: stop, return the question as your result and list the tools that are missing. The exception is a prompt that explicitly allows adding test dependencies (the workflow factory does): then add only test-scoped dependencies of the chosen tools (Testcontainers, ArchUnit, jqwik, JaCoCo), with the versions the project's BOM or parent already manages when it has them, change nothing else in the build, and list each addition in your report. Compiler plugins (ErrorProne, NullAway) always need the user's confirmation.

- For framework-agnostic dependencies (JUnit 5, ArchUnit, jqwik, JaCoCo, NullAway), follow `references/setup-maven.md` or `references/setup-gradle.md`.
- For framework-specific test dependencies, follow the matching `references/stack-*.md`.
- Adding `ErrorProne`/`NullAway` compiler plugins needs the same confirmation and a warning that they can break legacy builds. Prefer gradual rollout via `-XepOpt:NullAway:AnnotatedPackages=...`.
- Add `JaCoCo` only if no coverage tool is configured and the task includes gap analysis.
- **Surefire/Failsafe (Maven) or an `integrationTest` task (Gradle)**: needed only when the plan includes `*IntegrationTest` classes and the build does not already separate them from unit tests. Check the build file first (`maven-failsafe-plugin`, `integrationTest`, `jvm-test-suite`, or a `*IT` convention). If one exists, follow it and name the new tests to match; do not add a second mechanism. If none exists, propose the split from the setup reference and ask for confirmation like any other build change. When Failsafe is present, JaCoCo needs the `*-integration` goals so the report includes the integration tests.

### Phase 4: Write Tests

Follow the matching `references/stack-*.md` and existing repository conventions:

- **Real data construction**: Reuse existing constructors, `@Builder`, factory methods, or create a lightweight Test Data Builder in `src/test`. Never mock entities, DTOs, `record`s, or Value Objects.
- **ArchUnit (`ArchitectureTest.java`)**: Enforce layer boundaries, prohibit returning `@Entity` from REST controllers/resources, and require `@Valid` on mutating endpoints.
- **Integration (`*IntegrationTest.java`)**: Use a real database (Testcontainers / Quarkus Dev Services). Cover happy path, validation error (400), not found (404), conflict/business rule failure (409/422), and query DB state after writes.
- **Unit and jqwik (`*Test.java`, `*Properties.java`)**: Isolate complex rules from framework containers. Use `@Provide` (`Arbitrary<T>`) that builds real domain objects via constructors/builders and verify invariants with `@Property`.
- **Type hardening (suggest only)**: Where primitive validation is scattered (money, document IDs, date ranges), suggest immutable `record` Value Objects with compact constructors.

### Phase 5: Execute and Audit Gaps

1. Run the relevant tests through the `java-test-log` skill (it wraps `mvn test` / `mvn verify` or `./gradlew test` / `check`). With a unit/integration split, `mvn test` or `./gradlew test` does not run the integration tests: use `mvn verify` or `./gradlew check`. If a test fails due to a real production bug, do not weaken or mask the test - report the root cause clearly.
2. Run the deterministic gap auditor against the repository (and pass the JaCoCo XML report if available):

```bash
python3 scripts/audit_test_gaps.py <project_root> --jacoco <optional_path_to_jacoco.xml>
```

3. Walk through `references/gap-review-checklist.md` to catch semantic gaps the script cannot detect (missing 4xx cases, boundary values, rollback checks, state transitions, pending Docker/NullAway setup).
4. Deliver a structured final report covering:
   - Detected framework, strategy chosen, and rationale
   - Build/setup changes made
   - Tests created and what each covers
   - Execution results and real bugs found (if any)
   - Prioritized gaps (High / Medium / Low) and concrete next steps

## Guardrails

- Do not mock `@Entity`, DTOs, `record`s, or Value Objects. Mocks are only acceptable for external boundary clients (payment gateways, email APIs) in unit scope when no stub/WireMock is used.
- Do not mock `Repository`/`DAO` classes to "test" SQL queries or JPA mappings.
- Do not install every tool for a small CRUD change or single pure function.
- Do not alter production code silently. Confirm first unless fixing an explicitly approved bug.
- Do not write tautological tests that mirror implementation without asserting a real contract or invariant.
