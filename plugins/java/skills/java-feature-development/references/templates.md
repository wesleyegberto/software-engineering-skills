# Output Templates

Short skeletons for the phase files. Fill every section from real content; do not copy placeholder text.

## requirements.md

```markdown
# Requirements: $FEATURE

## Feature Description
## API Contract
## Acceptance Criteria
- [ ] ...
## Data and Persistence
## Integrations
## Non-Functional Requirements
## Out of Scope
```

## implementation.md

```markdown
# Implementation Summary: $FEATURE

## Files Created
- `<path>`: <one line>

## Files Modified
- `<path>`: <one line>

## Key Decisions
## Deviations from Architecture   (or "None")
## Migrations                     (or "None")
## Build / Test Commands Run      (command and result)
```

## quality.md

Consolidates `tests.md`, `review.md` and `verification.md`.

```markdown
# Quality Report: $FEATURE

## Test Suite            (from 05a: files, coverage areas, gaps)
## Verification Results  (from 05c: build, static analysis, tests passed/failed, coverage %, security scan)
## Code Review           (from 05b: findings by severity, overall assessment)
## Action Items          (Critical and High findings and failed gates that MUST be fixed before delivery)
```

## summary.md

```markdown
# Feature Delivery Summary: $FEATURE

## What Was Built            (2-4 sentences: the feature and its business purpose)
## Files Created / Modified  (complete lists, including test files)
## Database Migrations       (or "None")
## API Surface               (METHOD /path — description)
## Quality Assurance         (tests and coverage, verification result, review assessment, findings fixed)
## Points of Attention       (deferred Medium/Low findings and why, known limitations, tech debt, deviations from requirements)
## Impact Map                (parts of the application touched and how they interact)
## How to Test Manually      (numbered steps: start the app, call the endpoints, edge cases)
```
