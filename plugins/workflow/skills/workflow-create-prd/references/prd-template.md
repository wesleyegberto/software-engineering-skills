# PRD body template

Used by `/workflow-create-prd` Step 4, after the frontmatter.

# PRD: <Feature Name>

## Related Documents

- Detailed requirements: [spec.md](spec.md)
- Original source: [source.md](source.md) (only if it exists)

## Problem Statement

The problem the user faces, from the user's perspective (1 to 3 lines; detail in the spec).

## Solution

The solution, from the user's perspective (1 to 3 lines; detail in the spec).

## User Stories

A numbered list of user stories at capability level, one line each. Cover every capability of the feature; `/workflow-prd-to-plan` breaks them into implementable stories. Format:

1. As an <actor>, I want <capability>, so that <benefit>

## Implementation Decisions

- The modules to build or modify, and their interfaces
- Technical clarifications from the developer
- Architectural decisions
- Schema changes
- API contracts (summary; full contract in the spec)
- Specific interactions

## Testing Decisions

- What makes a good test (external behavior, not implementation details)
- Which modules will be tested
- Prior art for tests in the codebase

## Out of Scope

Summary (1 to 3 lines; full list in the spec).

## Further Notes

Only when relevant (omit for size M).
