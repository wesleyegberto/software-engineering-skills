---
name: refactoring-patterns
description: 'Apply named, behavior-preserving refactorings to fix code smells, guided by tests and small verified steps. Use when the user says "refactor this", "code smells", "extract method", "replace conditional", "long method", "god class", "duplicated code" or "technical debt" in existing code, or when preparing code for a new feature. Includes smell and complexity scripts and a refactoring plan template. For writing readable code from the start see clean-code; for design-level complexity see software-design-complexity; to avoid creating duplicates see anti-duplication; for public API changes see breaking-change-detector.'
license: MIT
metadata:
  author: wondelai
  version: "2.0.0"
  scope: implementation
---

# Refactoring Patterns

Refactoring is a sequence of small, behavior-preserving structural changes, each backed by tests. Never combine structural change with behavior change.

## Loop

1. Tests are green before you start. If they are not, or do not cover the code, write characterization tests first.
2. Name the smell you are fixing (`references/smell-catalog.md`), pick its refactoring, apply one small step.
3. Run tests; commit on green. If red, revert the last step instead of debugging it.
4. Keep refactor commits separate from feature commits ("two hats").

## Analysis workflow

1. Run the scripts for an objective baseline (suggest it even for inline code; ask the user to save it to a file first):
   `python scripts/detect-smells.py <file>` and `python scripts/analyze-complexity.py <file>`.
2. Review manually; list each smell with location and severity (Critical/High/Medium/Low).
3. Prioritize smells that block current work, cause bugs, or sit in the most-changed paths.
4. Present the smell report and ask for approval of priorities before changing code.
5. For a multi-step refactoring, use `templates/refactoring-plan.md` (target, smell, refactoring, micro-steps, risks, rollback).
6. After refactoring, include a metrics comparison (lines, cyclomatic complexity, maintainability index) using the complexity script; estimate if no file is available and say so.

## Smell to refactoring (quick map)

| Smell | Refactoring | Detail |
|-------|-------------|--------|
| Long method, comment explaining a block | Extract Method; Replace Temp with Query; Method Object when locals are tangled | `references/composing-methods.md` |
| Feature envy, God class, shotgun surgery, middle man | Move Method/Field, Extract Class, Inline Class, Hide Delegate / Remove Middle Man | `references/moving-features.md` |
| Primitive obsession, magic numbers, exposed fields or collections, type codes | Replace Data Value with Object, Symbolic Constant, Encapsulate Field/Collection, Type Code with Subclasses/Strategy | `references/organizing-data.md` |
| Nested or complex conditionals, switch on type, repeated null checks | Guard Clauses, Decompose/Consolidate Conditional, Polymorphism, Special Case (Null Object), Assertion | `references/simplifying-conditionals.md` |
| Duplicate code | Extract Method, Pull Up Method; extract on the third occurrence (Rule of Three) | `references/smell-catalog.md` |

Thresholds used as triggers: method over ~10 lines, class over ~200 lines, multiple methods sharing the same parameter group (Parameter Object).

`references/refactoring-workflow.md` covers preparatory, comprehension and litter-pickup refactoring, Branch by Abstraction and Parallel Change for large changes in production, and when not to refactor.

## When not to refactor

Code about to be deleted; no tests and none feasible to add first; cheaper to rewrite; performance tuning mixed in (refactor for clarity first, then profile and optimize the measured hot path).

## Common mistakes

- Renaming or moving without updating every caller (search all references, use IDE rename).
- Extracting many tiny methods with poor names: an extracted method's name must remove the need to read its body.
- Refactoring while adding features, or a big-bang rewrite instead of incremental steps.
- Refactoring condemned code without checking its remaining lifespan.

## Scoring (optional, when asked to assess code)

Rate structural quality 0-10: 9-10 no visible smells; 7-8 isolated smells, sound design; 5-6 smells across several areas; 3-4 large classes, deep nesting, pervasive duplication (tests must come first); 1-2 systemic (god objects, tangled responsibilities). Always state the score and the refactorings needed to reach 10.

## See Also

| Need | Go to |
|---|---|
| Migrate callers then delete legacy APIs, sweeps in verifiable units | [migration-sweeps.md](references/migration-sweeps.md) |
| Codemods for bulk edits | `build-the-lever` |
