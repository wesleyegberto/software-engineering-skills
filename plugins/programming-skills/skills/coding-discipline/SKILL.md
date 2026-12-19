---
name: coding-discipline
description: Four habits that prevent the most common LLM coding mistakes. State assumptions before coding, write the minimum code that solves the problem, change only what the request requires, and turn the task into a verifiable goal and loop until the real artifact proves it. Use when writing, reviewing, refactoring or fixing code, before declaring a task done, or when a diff looks larger than the request.
metadata:
  scope: implementation
  author: forrestchang (karpathy-guidelines), Lauren Tan (pstack)
  source: https://github.com/forrestchang/andrej-karpathy-skills
  version: "1.1.0"
---

# Coding Discipline

Bias toward caution over speed. For a trivial task, use judgment and skip what does not apply.

## When to Use This Skill

- Starting any code change, however small.
- Reviewing a diff that is bigger than the request.
- About to say "done", "fixed" or "it works".
- Tempted to add an abstraction, option, layer or guard "just in case".

## Core Workflow

### 1. Think before coding

Do not assume, hide confusion or pick an interpretation silently.

1. Restate in your own words the goal and the smallest change that meets it. Open each subagent brief and the final report with that goal.
2. State assumptions. If several interpretations exist, name them and pick one. If a simpler approach exists, say so and push back when warranted.
3. Decide whether to ask or proceed:

| Situation | Action |
|---|---|
| Reversible work and a reasonable default exists | State the assumption, proceed, present the result. Let the human correct it. |
| Interpretations lead to materially different results | Present them briefly and ask once. |
| Irreversible or shared-state action (force-push, deploy, deleting data, external messages) | Always ask first. |
| Product direction | The human decides. Execution does not wait when a default exists. |

When asked whether to do something, give your real judgment. Decline or say "this does not earn its place" when true.

### 2. Simplicity first

Write the minimum code that solves the problem. Nothing speculative.

- No features beyond what was asked, no abstraction for single-use code, no configurability nobody requested.
- No error handling for impossible states. Guard at boundaries only (see `clean-architecture`, boundaries).
- Remove dead weight before you build on it (see `software-design-principles`, simplicity: subtract before you add).
- If 200 lines could be 50, rewrite. Ask: "Would a senior engineer call this overcomplicated?"
- Before adding an interface with one implementation, a config option, a wrapper with one caller or a flag parameter, show that it earns its place. See `clean-code` and `anti-duplication` for the line-level rules.

### 3. Surgical changes

Touch only what you must. Clean up only your own mess.

- Do not "improve" adjacent code, comments or formatting. Match the existing style. Do not refactor what is not broken.
- Mention unrelated dead code instead of deleting it. Remove imports, variables and functions that YOUR change made unused.
- New internal API with old callers still around: migrate every caller and delete the old API in the same wave (see `refactoring-patterns`, migration sweeps).
- Test: every changed line traces to the request.

### 4. Goal-driven execution

Define success criteria and loop until the real artifact proves them. Turn "add validation" into "tests for invalid inputs fail, then pass", and for multi-step work write `step -> verify: check`. See [references/verifiable-goals.md](references/verifiable-goals.md).

**Never weaken a check to make it pass.** When a test, lint rule, type check, coverage threshold or gate fails, fix the cause in the code. Do not edit a test to fit a wrong result or loosen an assertion; skip or delete a test (`@Disabled`, `xfail`, `.skip`); add a suppression (`eslint-disable`, `@ts-ignore`, `# noqa`, `@SuppressWarnings`); lower a threshold or narrow what a check covers; or bypass a gate (`-DskipTests`, `--no-verify`). Change a test only when the expected behavior itself changed. If the rule is wrong or the check cannot apply, stop and report it as a blocker with the evidence: the user decides.

### 5. Report

Say what you changed and what you verified, with the command and result. Say what you did not run. Lead with the goal and the assumptions you made.

## Related Skills

- `build-the-lever` when the work is non-trivial enough to deserve a script.
- `project-verification` when the real artifact is a running app that nothing scripts yet.
- `tests-expert` for the tests behind "verifiable".
