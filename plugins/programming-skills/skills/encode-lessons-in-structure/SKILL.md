---
name: encode-lessons-in-structure
description: Turn recurring corrections into structure that makes the mistake impossible, instead of more instructions. Order of preference is architecture, types, lint with an error that names the fix, tests, and docs last. Use when you catch yourself writing the same instruction twice, when the user corrects the same mistake again, when auditing CLAUDE.md, AGENTS.md, rules or skills for prose that code could enforce, or when mining a session for learnings.
metadata:
  scope: architecture
  author: Lauren Tan (pstack)
  source: https://github.com/cursor/plugins/tree/main/pstack/skills/correct
  version: "1.0.0"
---

# Encode Lessons in Structure

An instruction is a symptom. Nothing fails when an agent skips a sentence in `CLAUDE.md`, so a rule that matters must live where skipping it breaks something.

Assume every contributor is an agent that sees only the files it opened, copies the nearest example and takes the shortest path that compiles. Design the repo so a change that looks right from one file is right for the whole repo.

## When to Use This Skill

- The user corrects the same mistake a second time, or you write the same instruction a second time.
- Reverts, review comments or workaround comments show a repeated mistake class.
- `CLAUDE.md`, `AGENTS.md`, rules or skills have grown and nobody knows which lines still earn their place.
- A session ended and its learnings should land somewhere durable.

## Core Workflow

1. **Find the mistake classes.** Read recent commits, reverts, review comments, agent instruction files and comments that explain workarounds. A class counts once it has happened twice.
2. **Fix each class at the highest level that works.**
   1. Eliminate it with architecture: one owner per piece of state, one supported way per task, internals hidden so the wrong import fails, one source of truth instead of hand-synced lists, old ways and dead code deleted.
   2. Enforce it with types so the bad state cannot be written. If bad code still compiles, add a lint or CI check whose error names the file, type or function to use instead. If the pattern is already common, fail only when a change adds more.
   3. Test the behavior. Fix or delete any test that passes when the behavior breaks, or fails when only internals change (see `tests-expert`).
   4. Write docs or agent rules last, only for judgment calls.
3. **Fix and prove.** Fix the most frequent classes now, one commit each. Prove each new check fails on a real past mistake. Run the same command locally and in CI. Exceptions go on the offending line with a reason, an expiry date and a human's approval.
4. **Keep a rule table** in the agent instruction file that pairs each rule with what enforces it. When corrected, fix the mistake and add the rule. If the rule already existed and nothing enforces it, that is a repeat: fix it at the highest level in the same change. Drop a rule once its mistake cannot happen.
5. **Reflect at the end of a session.** Mine the conversation for corrections and discovered quirks, and route each to a structural fix or a skill edit (see [references/session-reflection.md](references/session-reflection.md)).

If a lesson needs judgment and cannot be encoded, make the instruction more prominent and add an example of the failure mode.

## Modes

| Request | Reference |
|---|---|
| "Stop agents repeating mistakes in this repo" | [correct-workflow.md](references/correct-workflow.md) |
| "Audit CLAUDE.md / rules / skills for prose that code could enforce" | [prose-audit.md](references/prose-audit.md) |
| "Prove the surviving prose earns its place" | [blinded-ablation.md](references/blinded-ablation.md) |
| "Mine this session for learnings" | [session-reflection.md](references/session-reflection.md) |

## Output

Report each mistake class with its evidence, the level you picked, and why a higher level did not work.

## Related Skills

- `build-the-lever` for the script or lint that carries the lesson.
- `clean-architecture` and `software-design-principles` for the structure that removes the mistake.
- `git-guardrails` as an example of a rule enforced by a hook, not by prose.
