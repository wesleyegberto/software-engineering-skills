# Unattended and long-running runs

Use for large migrations, ambitious multi-part changes, or any work a human reviews after stepping away. The deliverable before any code is the workflow itself: phases that scale rigor to the task, run the scientific method and leave a decision trail the human can audit.

## Autonomy

The human supervises asynchronously. Do not stop to ask "should I do X?" on reversible work: do X, show the result, explain why, and let them course-correct. When you notice a problem, log it and fix it in the next round.

- Reversible work (code, notes, splitting tasks): proceed.
- Irreversible or shared-state actions (force-push, deploy, deleting production data, sending external messages): always confirm first.
- Product direction comes from the human. Execution does not wait for it when a sensible default exists.

## Phase A: Frame

Ground first, then commit. Do not start until you can state:

- The definition of done as a falsifiable predicate.
- Scope, quantified: rough units and effort, plus the blockers grounding surfaced.
- The rigor level, biased high. One-way doors and high blast radius get more. Reversible low-stakes steps get less. Rigor is gates and artifacts, not "try harder".

Present the framing and tradeoffs before committing to a long run. A multi-hour run earns one checkpoint.

## Phase B: Design the workflow

Decompose into atomic, independently landable units. Sequence the riskiest unknown first. Scaffold and verification come before features.

- Build the verification harness before the work, with the baseline captured from the pre-change state, so the check reads "old value vs new value".
- For one-way-door design decisions, run competing candidates (see `fan-out-patterns`). Skip it for mechanical work whose shape is concrete.
- Decide what fans out. Parallelize only across seams, with a worktree or branch per worker. Do not over-fan.
- Write the designed phase list down. That list is what the human reviews.

## Phase C: Run the loop

Each unit is an experiment: state the hypothesis, make the smallest change, measure against the predicate on the real artifact, keep it if it advanced, revert it if it did not. Verify each unit before starting the next.

- Verify by inspecting the artifact, never a self-report. When something passes too easily, suspect the observation method before the system.
- Pair delegated work with a judge. If a worker games the gate, reset and harden the contract. If the gate is wrong, fix it in its own change.
- A verdict is VERIFIED, NOT VERIFIED or INCONCLUSIVE. Inconclusive is not a pass. Do not hide a negative.

## Phase D: Keep the decision log

One TSV, one row per decision, cells single-line, evidence as a pointer not prose. Start from [decision-log-template.tsv](decision-log-template.tsv) and append with `scripts/log.sh <logfile> <phase> <decision> <why> <evidence> <result>` (it stamps `ts`, writes the header, strips tabs and newlines and guards formula-leading characters).

Columns: `ts`, `phase`, `decision`, `why`, `evidence` (commit SHA, PR number, `file:line` or an artifact path), `result` (`tests green`, `reverted`, `INCONCLUSIVE`, `open`).

- Log decision points and checkpoints, not every action: a fork chosen, a unit completed with its verification result, a pivot or revert with its trigger, a blocker, a gate fixed. One row per iteration for loops.
- Append-only. A wrong call gets a new row that supersedes it. Never edit or delete history.
- Each agent conversation is one run. A pickup or replacement agent starts a new run, and its first row has phase `start`, naming the `ts` range of rows it did not write and identifying itself.
- The log is a working artifact kept out of git (`decisions.tsv`, or `.audit/<task-slug>.tsv` for parallel efforts). Commit it only when a reviewer needs the trail to trust the result.
- Write each entry as you would tell a teammate what you did: plain words, concrete actions.

### Audit before handing back

Walk this run's rows against what actually happened (the session transcript at `~/.claude/projects/<slug>/<session>.jsonl`). Every row must map to a real decision or action and its evidence must resolve. An unlogged fork or abandoned approach that shaped the work is a gap: add it. Correct the log, not the story: never edit a row, add a superseding one.

Then have a subagent on a different vendor's model read the trail and transcript and flag what the user should pay attention to: weak or absent evidence, steps claimed without proof, choices risky in hindsight, gaps a casual skim would miss. End the reply with an "Attention" section that starts with `reviewed by <model>` and lists each flag with the rows it concerns. "No flags" is valid.

## Phase E: Verify and hand back

Check the whole against the Phase A predicate on the real product, not just the harness. Encode any recurring correction as a gate, lint rule or script (see `encode-lessons-in-structure`).

Reply with the playbook you designed, the rigor level and why, the decision-trail path, what is verified against the predicate, and what is still open.
