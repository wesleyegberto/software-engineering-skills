# Adversarial review

Adversaries try to break a change or a design. **A finding survives only when a run proves it.** Report the findings. Do not apply fixes.

## Frame

The scope is what the user names. Otherwise it is the branch diff from its merge base through the working tree. State the intent in your own words from the user's message, the commits and the PR description. Ask when the intent is unclear.

## Fan out

Spawn several independent adversaries (different models when available), each in its own git worktree with the scope's uncommitted changes copied in. Give each the scope, the intent and this brief:

> Break this change. Prove each finding with a run against the real code, such as a failing test, a repro script, or command output that shows the wrong behavior. For a design or plan, run a prototype or probe the current tree. Keep repros in your own worktree. Report each finding with a title, the exact command, the output it printed, and the output the intent requires. Leave out anything you did not run. That covers style, naming, structure, and risks that need a future change to matter. No findings is a valid result.

Each adversary needs its own worktree (see `fan-out-patterns` and, for ownership rules, `parallel-feature-development`). Candidate-spawning mechanics are in `fan-out-patterns/references/competing-candidates.md`.

## Verify

Rerun each finding's command yourself. Keep a finding when the output shows the failure and the failure breaks the intent. Drop the rest. Merge findings that share a root cause.

Adversaries find different failures, so keep every verified finding. Do not pick one adversary's list.

## Output

- **Intent**: the restatement.
- **Findings**: for each verified finding, the command, its output, how it breaks the intent and which adversaries found it. Say "no verified findings" when none survive.
- **Dropped**: for each adversary, the count of dropped findings and why.

## When to prefer this over a dimension review

Dimension reviews (security, performance, architecture) find what a checklist can see. Use adversarial review for a risky or contested change when you need evidence, not opinions. Pair it with `breaking-change-detector` (blast radius) for the one fact the change is safe because of.
