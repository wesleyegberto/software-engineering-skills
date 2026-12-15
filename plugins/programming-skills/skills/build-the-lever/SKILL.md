---
name: build-the-lever
description: Build the tool that does or proves the work (a codemod, script, generator, rerunnable check, or a skill that delegates follow) instead of doing non-trivial work by hand. The tool is the artifact a reviewer can rerun. Use when doing bulk edits, migrations, analyses, audits, measurements, repeated checks, fan-out to subagents, or any task where doing it by hand would not be rerunnable.
metadata:
  scope: implementation
  author: Lauren Tan (pstack)
  source: https://github.com/cursor/plugins/tree/main/pstack/skills/principle-build-the-lever
  version: "1.0.0"
---

# Build the Lever

When the work is not trivial, build the tool that does it or proves it instead of working by hand. The bar is triviality, not repetition. A reviewer can rerun a tool. A reviewer cannot rerun your hands.

## When to Use This Skill

- Editing many files in the same way (rename, API migration, import swap).
- A migration or analysis whose result a reviewer must trust.
- A check you will run more than once (verify output, compare two runs, audit a config).
- Before fanning out to subagents: write the recipe once instead of repeating it in every brief.
- You catch yourself doing the third similar step manually.
- Behavior can only be proven by running the real app and nothing scripts that yet (see `project-verification`).

Skip the tool only for a couple of obvious edits.

## Core Workflow

1. **Do the first unit by hand.** It tells you what the tool must do and what "correct" looks like.
2. **Build the smallest tool that does or proves the job.** A script, codemod, generator or check. Never a framework.
3. **Prove it by rerunning on the first unit.** Its output must match your manual result.
4. **Make it safe to rerun.** Idempotent: derive each step from the state that exists, not from what the previous run meant to do.
5. **Run it unit by unit and keep the artifact.** Check each result before the next (see `coding-discipline`, verifiable goals). Commit the tool when the work outlives the session. No script, codemod, generator or delegate skill in the diff means the principle was not applied.

## Choosing the lever

| Work | Lever |
|---|---|
| Mechanical edit across files | Codemod or `sed`/`ast-grep` script with a dry run |
| A rule agents keep breaking | Lint or CI check (see `encode-lessons-in-structure`) |
| A claim about behavior | A script that calls the real code and fails loudly (see `breaking-change-detector`, blast radius) |
| Proof that a UI, CLI or service works end to end | A project-local verify skill that launches and drives the app (see `project-verification`) |
| A measurement | A harness that prints counts of errors and work done (see `performance-measurement`) |
| Judgment over many items | A skill with the recipe, verification contract and fences, which the delegates read and cannot edit |

A deterministic tool beats fan-out. When you do fan out, write the recipe, the verification contract and the fences as one skill.

## Constraints

- Smallest script that does the job. If the tool is bigger than the work, do the work.
- Operations must converge to the same end state however many times they run, and wherever a previous run stopped. Write to a temporary path and rename into place.
- Do not treat a tool's output as proof until you have seen it fail on a known-bad input.

## Related Skills

- `coding-discipline` for keeping the tool as small as the job.
- `encode-lessons-in-structure` when the lever is a lint or type.
- `fan-out-patterns` for fan-out after the recipe exists.
