---
description: Refactoring and best-practices review of code changes, files or pasted code — code smells, simplification, naming, coupling, testability, language/framework conventions. Proposes the few refactorings worth doing, with a safe order and the tests to have first.
argument-hint: "[path | git range | pasted code] (empty: current changes)"
---

# Refactoring and Best-Practices Review

## Target

$ARGUMENTS

- Empty: the current changes — `git diff HEAD` plus the untracked files (`git status --porcelain`; open them with Read).
- A file or directory: those files. A branch or git range: `git diff <range>`. Pasted code: that code.

Read the project's conventions first when they exist (`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, linter config, neighboring code): they win over generic advice.

## Criteria

- **Smells:** long functions (> ~30 lines) or parameter lists (> 4), large classes/modules, duplicated logic, feature envy, data clumps, primitive obsession, complex conditionals.
- **Simplification:** guard clauses instead of nesting, flattened structures, simpler expressions, dead code.
- **Naming:** names that do not say what the thing does, or are inconsistent with the rest of the code.
- **Coupling and cohesion:** high-level logic tied to concrete implementations, circular dependencies, layer violations, mixed responsibilities.
- **Testability:** hidden dependencies, side effects mixed with logic, global state.
- **Conventions:** idioms of the language/framework version in use, deprecated APIs, magic numbers/strings, hardcoded configuration.

Suggest a design pattern only when it removes real duplication or conditional complexity that exists today, never for hypothetical needs. Leave formatting to the linter.

## Output

At most ~10 refactorings, by impact (HIGH, MEDIUM, LOW):

```markdown
### [HIGH] path/to/file.ts:42-90 — One-sentence summary
Why it hurts (what is hard to change or test today).
Refactoring: the steps, with a short before/after only when it is not obvious.
```

Then:

1. **Safe order:** the sequence to apply them in small, behavior-preserving steps.
2. **Tests first:** the behavior to cover before refactoring, where coverage is missing.

With nothing worth changing: say so in one line.
