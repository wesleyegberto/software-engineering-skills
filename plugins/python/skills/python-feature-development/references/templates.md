# Templates

Skeletons for the artifacts the orchestrator saves.

## Requirements

```markdown
# Requirements: $FEATURE

## Feature Description

[From Q1]

## API Contract

[From Q2 — endpoints, methods, request/response shapes, or CLI/function signature]

## Acceptance Criteria

- [ ] [Criterion 1]
- [ ] [Criterion 2]

## Data and Persistence

[From Q4 — models, relationships, schema changes]

## Integrations

[From Q5 — external services, queues, third-party APIs]

## Non-Functional Requirements

[From Q6 — latency, rate limiting, auth, async execution]

## Out of Scope

[From Q7]
```

## Implementation summary

```markdown
# Implementation Summary: $FEATURE

## Files Created

- `app/features/feature/router.py`: Route definitions and request validation.
- `app/features/feature/service.py`: Business logic.
- `app/features/feature/repository.py`: Data access layer.
- `app/features/feature/schemas.py`: Pydantic request/response schemas.
- `alembic/versions/xxxx_add_feature_table.py`: Database migration.

## Files Modified

- `app/main.py`: Registered new feature router.
- `app/models/__init__.py`: Exposed new model.

## Key Decisions

- [Decision 1 and rationale]
- [Decision 2 and rationale]

## Deviations from Architecture

- [Any deviations and why — or "None"]
```

## Delivery summary

```markdown
# Feature Delivery Summary: $FEATURE

## What Was Built

[2-4 sentence description of the feature and its business purpose]

## Files Created

[Complete list from implementation.md + quality.md test files]

## Files Modified

[Complete list of modified files]

## Database / Schema Changes

[List of migration files and what they do — or "None"]

## API Surface

[List of new endpoints: METHOD /path — brief description]

## Quality Assurance

- Tests: [list of test files and what they cover]
- Code review assessment: [overall assessment]
- Issues resolved: [list of Critical/High findings addressed, or "None found"]

## Points of Attention

[List any Medium/Low review findings NOT fixed — explain why deferred and recommended follow-up]
[Any known limitations, TODO comments, or tech debt introduced]
[Any deviations from requirements and why]

## Impact Map

[Which modules and parts of the application were touched and how they interact]

## How to Test Manually

1. [Step 1 — e.g., "Install dependencies: uv sync"]
2. [Step 2 — e.g., "Run migrations: alembic upgrade head"]
3. [Step 3 — e.g., "Start server: uvicorn app.main:app --reload"]
4. [Step 4 — e.g., "Call the endpoint: curl -X POST /api/features ..."]
5. [Step 5 — edge cases to verify manually]
```
