---
name: fan-out-patterns
description: Coordinate parallel subagents on one question or artifact, outside a feature workflow. Covers slices for coverage, races between identical briefs, competing candidates with a base pick and grafts, and adversaries that must prove findings by running code. Use when a task needs several independent attempts, parallel coverage or exploration, a bake-off between designs, or a second opinion from another model, and when one attempt at a non-trivial artifact would lock in the wrong shape.
metadata:
  scope: analysis
  author: Lauren Tan (pstack)
  source: https://github.com/cursor/plugins/tree/main/pstack/skills/swarm
  version: "1.0.0"
---

# Fan-Out Patterns

Run several agents on the same goal, then drain them into one result. This skill is about the coordination: framing, briefs, aggregation. For splitting one feature across agents with file ownership, see `parallel-feature-development`.

## When to Use This Skill

- One attempt at a design, API shape or algorithm would lock in the wrong shape.
- You need coverage across many slices (modules, files, scenarios) in parallel.
- You want a second opinion from another model, or a race with a declared selection rule.
- A risky change needs adversaries trying to break it.

Skip it for mechanical work whose shape is already concrete. If the shape is known, fan out as slices or a race, not as competing candidates.

## Pick the shape

| Shape | Use when | Reference |
|---|---|---|
| Slices | The work partitions cleanly and every slice needs a result | [swarm-protocol.md](references/swarm-protocol.md) |
| Race | N workers on identical briefs, with `first pass`, `rank all` or `best-of` declared up front | [swarm-protocol.md](references/swarm-protocol.md) |
| Competing candidates | Exploration only: the right shape is unknown, so N attempts feed a decision (pick a base, graft the best parts) | [competing-candidates.md](references/competing-candidates.md) |
| Adversaries | Break a change, and keep only findings proven by a run | `multi-reviewer-patterns` (adversarial review) |

## Core Workflow

1. **Frame.** State the done predicate and the report the fan-out must return. Derive a rubric of 3 to 6 gradeable criteria when candidates compete.
2. **Brief.** Every brief stands alone: goal, scope, exact slice or arm, how to verify, what to report. Candidates see the task, never the rubric.
3. **Fan out.** Spawn all workers in one message, in the background, each with its own writable output (a git worktree or scratch directory). Never share a writable path.
4. **Aggregate.** Read the terminal results. Drop a result that lacks the evidence its brief demands and respawn once. Record a gap after a second miss. A gap is not a pass.
5. **Report.** One consolidated report: result table, issue one-liners, gaps and dropouts, the selection rule. Do not paste raw worker dumps.

## Rules

- Reports use `PASS`, `ISSUES` or `BLOCKED` with evidence. A worker that can prove a defect lists every issue it can prove.
- If a worker drops out, proceed with N-1 and say so.
- When workers measure or verify commits, the brief names the exact SHAs and the method, and the worker records both.
- A judge or second opinion comes from a different vendor than the parent. Judges score by anonymous label, never by model name.
- If candidates converge, ship the consensus. If they diverge wildly, the frame was under-specified: reframe and rerun instead of averaging.

## Related Skills

- `parallel-feature-development` for file ownership and merging when the fan-out writes production code.
- `build-the-lever` for writing the recipe once before fanning out.
- `multi-reviewer-patterns` and `breaking-change-detector` (blast radius) for review fan-outs.
