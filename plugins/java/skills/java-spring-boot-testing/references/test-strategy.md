# Test Strategy — What to Test, at Which Layer, and How Many

Read this BEFORE writing any test. The goal is **the fewest tests that would catch a real regression**, not coverage.

## 1. Choose the layer by the kind of code

| Code under test | Test type | Collaborators |
|---|---|---|
| Pure logic: calculators, policies, validators, mappers with rules, state machines | Plain JUnit unit test, no Spring, no Mockito | None — inputs and outputs |
| Orchestration: services, use cases, managers, workers, schedulers | **Integration test** with the real stack (`@SpringBootTest` / slice + Testcontainers) | Real internal beans and real DB; fake only the process boundary |
| HTTP contract: status codes, validation, security, serialization | One slice or `@SpringBootTest` test per endpoint behavior | Real service layer when feasible; stub only external systems |
| Persistence: custom queries, projections, constraints | `@DataJpaTest` / repository IT on the real database | Real DB |
| Trivial code: getters, records, DTOs, entities without logic, config classes, mapper that only copies fields | **No test** | Covered indirectly by the integration tests |

If the project already has an `Abstract*IT` base class, Testcontainers setup, a `Fake*Client`, or `MockWebServer` helper, **extend it. Do not create parallel infrastructure.**

### Simple CRUD: end-to-end only

A component with no business logic (create/read/update/delete over one entity, field validation, no calculations or state rules) gets **end-to-end integration tests only** — real HTTP layer + real service + real DB (`@SpringBootTest` with Testcontainers, reusing the project base class). No unit tests, no mocked service/repository, no separate controller/repository slice tests.

- One test for the main flow (create → get → update → delete), asserting persisted state and response.
- One 404 case; one 401/403 case if the endpoint is secured.
- **Annotation validation** (`@NotBlank`, `@Size`, `@Email`...): one request with an invalid payload asserting 400 and the error body shape. Do not test each field or each annotation — that tests the framework.
- **Business rule in the service with branches** (limits, state transitions, calculations): extract it as pure logic and unit-test it without mocks, one test per rule/boundary.
- **Rule that needs the database** (uniqueness, "cannot delete if referenced"): integration test with real DB, not a unit test with a mocked repository.

Add unit tests only when real logic appears. If a CRUD grows rules, move those rules to a pure class and test them there.

## 2. Mock only at the boundary

Mock/fake: external HTTP APIs, message brokers, payment gateways, clock, random, email/SMS — things outside the process.

Do NOT mock: your own repositories, policies, services, notifiers, mappers, validators. A test that mocks internal collaborators and ends with `verify(...)` asserts the **wiring**, not the behavior. It breaks on every refactor and proves nothing about correctness. Rewrite it as an integration test, or delete it if an integration test already covers the flow.

Smell test: if renaming a private collaborator or merging two services forces you to edit the test while behavior is unchanged, the test is coupled to implementation.

## 3. One flow, one layer

- Test each business flow end to end **once**, at the highest layer that is still fast (integration with real DB).
- Do not re-test the same flow at unit level + service level + controller level + worker level.
- Edge cases of a rule go in the **rule's own unit test** (layer 1 above), not repeated through the full stack.
- Before adding a test, search for existing tests of the same flow (`grep -rl "<ClassName>" src/test`). If one covers it, extend it with the new case or add nothing.

## 4. Budget (hard limits unless the spec requires more)

| Item | Limit |
|---|---|
| Tests per public method of pure logic | Happy path + one per distinct business rule/branch + boundaries that change the outcome |
| Test classes per feature | ≤ 1 unit class per pure-logic class, ≤ 1–2 integration classes per flow |
| `@ParameterizedTest` rows | ≤ 8 per test. Choose **equivalence-class representatives and boundaries**, never a cartesian product |
| Test classes for one production class | 1 (no `...FailureTest`, `...EdgeCaseTest`, `...MongoTest` siblings for the same class) |
| New tests for a trivial feature (CRUD field, simple endpoint) | A handful: happy path, main validation error, authorization if applicable |

Parameterization is not free coverage. 300 rows over a 70-line calculator means the table is enumerating inputs instead of rules. If rows do not each represent a different rule or boundary, remove them. Prefer `@MethodSource` listing the rule table (tier boundaries, rounding edges) over generated combinations (`@EnumSource` × `@ValueSource` × …).

## 5. Do not test

- The framework (Spring wiring, Jackson/Mongo/JPA mapping of plain fields, `@ConfigurationProperties` binding of simple values). One `ApplicationContext` smoke test covers context startup — do not add per-config or per-repository smoke tests.
- Getters, setters, constructors, `equals/hashCode/toString`, records.
- Entity/DTO classes that carry no logic, and their JSON/BSON round trips. Test serialization only for custom serializers or an external contract.
- Test doubles themselves (`Fake*`, test builders, test utilities).
- Private methods. Test them through the public behavior.
- Language or library behavior (`List.of` is immutable, `Optional.empty` is empty).

## 6. Quality gates before finishing

For each test, answer: *what real bug would make this test fail?* If you cannot name one, delete it.

- Name states behavior and condition: `rejects_transfer_when_balance_insufficient`.
- Asserts on observable outcome (returned value, persisted state, HTTP response, published message), not on `verify(mock).method()`.
- Would still pass after a behavior-preserving refactor.
- Not a duplicate of another test's scenario with different literal values.

## 7. Coverage is a report, not a target

Never write tests to raise a coverage number. Low coverage on a trivial class is fine; a missing test for a business rule is not. Use coverage only to find **untested branches of real logic**, then add the one test that exercises that branch.

## 8. Review/cleanup of an existing suite

When asked to reduce or audit tests: list tests by class with execution counts (`target/surefire-reports`), then classify each class as *keep*, *merge into integration test*, or *delete* using sections 1–5. Prefer deleting a test covered by a broader integration test over keeping both.
