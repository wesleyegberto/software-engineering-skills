# Competing candidates

Spawn N parallel candidates at the same task, pick a base and graft the strongest parts of the losers into it.

**Use only for exploration:** the right shape of a non-trivial artifact (design, API shape, algorithm, prompt) is unknown and one attempt would lock in the wrong one. When the shape is known and the work is execution, do not compete: split it into slices or race identical briefs with the [swarm protocol](swarm-protocol.md). Candidates are throwaway inputs to a decision, so the winner is re-verified, not merged blind.

Open a todo list with one entry per phase: Frame, Fan out, Cross-judge, Pick, Graft, Verify.

## Phase A: Frame

Every candidate gets the same prompt, so the prompt is the contract.

1. State the artifact each candidate produces.
2. Derive a rubric of 3 to 6 concrete, gradeable criteria for this task. It is the picker's tool. Candidates see only the task.
3. Pick the runners: ideally different models. Repeat one model when the work is generation-bound, not judgment-sensitive. Keep at least two.
4. Give each candidate its own output location (a git worktree, otherwise `/tmp/<slug>/candidate-<n>/`). Never share a writable path (see file ownership in `parallel-feature-development`).

## Phase B: Fan out

Spawn all N in one message, in the background. Each gets the task, the path to the shared grounding, its own output path, and instructions to produce the artifact plus a short rationale naming the alternatives it considered and rejected. If a candidate produces nothing, proceed with N-1 and note it.

## Phase C: Cross-judge

After all candidates finish, spawn one read-only judge from a different vendor than the parent. It scores each candidate by path label (never model name) on each rubric criterion and recommends a base. If no other vendor is available, skip the judge and say so.

## Phase D: Pick a base

Read every candidate end to end. Score against the rubric criterion by criterion, not on feel, and compare with the judge. Agreement confirms the pick. Disagreement means a bias or an ambiguous rubric: read both rationales. Pick the base a future maintainer can extend most easily without breaking invariants. When tied, prefer the cleaner boundary or the smaller API.

## Phase E: Graft

Walk each loser once more for what is worth porting, usually one or two things, not most of it. Fold each graft in by hand so the result stays coherent under one mental model. If candidates converge on one shape, ship the consensus and skip the graft. If they wildly diverge, the frame was under-specified: reframe and rerun instead of averaging.

## Phase F: Verify

Verify the synthesized artifact like any other output, against the real thing. If verification finds a problem the arena missed, either the frame was wrong (rerun) or a candidate caught it and you missed the graft (back to E).

## Output

One synthesized artifact with a short note: the base and why, the judge's verdict (or that it was skipped), each graft with its source, what was rejected, convergence or dropouts, and the verification result.
