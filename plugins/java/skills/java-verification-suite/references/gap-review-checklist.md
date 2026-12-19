# Gap Review Checklist (Phase 5)

Run `scripts/audit_test_gaps.py` first, then review these semantic checks against the diff and test results:

## Automated Checks (from `audit_test_gaps.py`)

- [ ] Zero forbidden mocks on `@Entity`, DTOs, `record`s, or Value Objects
- [ ] Zero `Repository`/`DAO` mocks inside integration tests
- [ ] Every mutating endpoint (`POST`/`PUT`/`PATCH`) with a request body has `@Valid` or `@Validated`
- [ ] All target endpoints, services/beans, and repositories/DAOs have corresponding tests
- [ ] Low-coverage classes from `jacoco.xml` (if present) are reviewed and triaged

## Semantic Checks (Human/Agent Review)

- [ ] **Real object construction**: Every test constructs complete, valid objects via constructors, builders, or test data builders
- [ ] **Error paths**: Endpoints cover 400 (validation), 404 (not found), and 409/422 (business rule/conflict) where applicable
- [ ] **Persistence verification**: Write endpoints query the real database after execution
- [ ] **Edge cases & invariants**: Zero, negative, empty collections, duplicates, boundary scales, and invalid state transitions are tested
- [ ] **Transactions**: Critical multi-write methods verify rollback behavior on failure
- [ ] **Multi-tenant isolation**: Where `tenant_id` exists, queries/endpoints verify cross-tenant access is blocked
- [ ] **Pending setup**: Document anything skipped or deferred (e.g., Docker unavailable, NullAway awaiting user confirmation)
