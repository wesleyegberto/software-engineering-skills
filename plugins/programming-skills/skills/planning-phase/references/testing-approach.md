# Testing approach

Detail for `planning-phase` step 6.

Plan tests by behavior and level, not by count or coverage percentage.

| Level | Use for | How |
|-------|---------|-----|
| Unit / parameterized | A rule with many input combinations (fee calculation, validation) | One parameterized test over a table of cases, not one test per case |
| Integration | A use case end to end through its public entry point | Real persistence (Testcontainers) and fake servers for external HTTP; no mocks of internal collaborators |
| E2E | A critical user journey only | 1 to 3 in the whole feature |

Do not test getters, DTOs, mappers, or framework wiring; mocking repository/policy/notifier to verify calls tests the wiring, not the behavior, and breaks on every refactor. Cover each acceptance criterion once, at the cheapest level that proves it. Reuse the project's base test classes and conventions.

Plan format:

```
Enrollment (EnrollmentService)
- Integration: enroll → persisted + event emitted; duplicate → 409; course full → 422
- Parameterized: seat-availability rule (capacity × enrolled × waitlist)
- E2E: student enrolls in a course from the dashboard
```
