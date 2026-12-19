---
name: java-spring-boot-testing
description: 'Guide to focused testing in Spring Boot — what to test, at which layer and how many tests (test-strategy), plus how-to for unit tests, controller tests (MockMVC standalone, @WebMvcTest, MockMvcTester, @SpringBootTest, WebTestClient), JPA repository tests, Testcontainers, Spring Cloud Contract, and stress testing. Use when writing or reviewing any Spring Boot test.'
metadata:
  scope: testing
  version: "1.1.0"
  related-skills: java-spring-boot-expert, java-feature-development, java-verification-suite
---

# Spring Boot Testing

Guide to testing strategies and examples for Spring Boot applications.

## When to Use This Skill

- Write unit tests for services and components (JUnit 5 + Mockito)
- Write controller tests: unit (standalone MockMVC) or integration (@WebMvcTest, @SpringBootTest)
- Test JPA repositories with `@DataJpaTest`
- Use Testcontainers for real database integration tests
- Implement Consumer Driven Contracts with Spring Cloud Contract
- Diagnose or simulate thread pool starvation
- Benchmark performance with JMH

## Reference Guide

**Always read `references/test-strategy.md` first** — it decides what to test, at which layer, and how many tests. The other references only show *how* to write a test you already decided to write.

| Topic | Reference | Load When |
|-------|-----------|-----------|
| Test Strategy | `references/test-strategy.md` | ALWAYS, before writing, reviewing or reducing tests |
| Controller Tests | `references/controller-tests.md` | MockMVC standalone, @WebMvcTest, MockMvcTester, @SpringBootTest + MockMvc/TestRestTemplate, WebFluxTest + WebTestClient |
| Unit Testing | `references/unit-testing.md` | Service/component tests with Mockito, parameterized tests, test data builders |
| JPA Tests | `references/data-jpa-test.md` | @DataJpaTest, TestEntityManager, H2, real database, rollback, ordered tests |
| Testcontainers | `references/testcontainers.md` | PostgreSQL container, DynamicPropertySource, AbstractIntegrationTest |
| Test Configuration | `references/test-configuration.md` | application-test.yml, @TestConfiguration, TestDataFactory |
| Contract Testing | `references/contract-testing.md` | Spring Cloud Contract, Consumer Driven Contracts, WireMock stubs |
| Mock vs REST Test | `references/mock-vs-rest.md` | MockMvcTester vs RestTestClient selection guide (Framework 7) |
| REST Test Client | `references/rest-test-client.md` | RestTestClient bind modes, integration testing across the pyramid (Framework 7) |
| Stress Testing | `references/stress-testing.md` | Thread pool starvation with JMeter, JMH micro-benchmarks |

## Running Tests

Run tests through the `java-test-log` skill, not raw `mvn test` / `gradle test`: it writes the full build log to a file and prints only the result and the failed tests (message, trimmed stack trace, captured output). Re-run only the failing tests while fixing, then the full suite once.

## Testing Best Practices

- **Fewest tests that catch a real regression.** Coverage is a report, never a target. No coverage threshold.
- **Pure logic → plain unit test. Orchestration → integration test with real internal beans and real DB.** Do not unit-test services by mocking their repositories/policies/notifiers.
- **Mock only the process boundary** (external HTTP, broker, clock). Never mock your own classes.
- **Reuse the project's existing test infra** (`Abstract*IT`, Testcontainers config, fakes). Do not create parallel ones.
- **Test each flow once**, at one layer. Check existing tests before adding new ones.
- **Do not test** getters, records, DTOs, entities without logic, plain field mapping, config classes, or test doubles.
- **Parameterized tests: ≤ 8 rows**, one per rule/boundary — not input enumeration.
- Assert observable outcomes, not `verify()` on internal collaborators.
- Follow AAA; name tests by behavior (`@DisplayName` or descriptive method name).
- Test security (`@WithMockUser`) and validation once per endpoint behavior, not once per field combination.
- Keep tests fast and independent — avoid shared mutable state.
