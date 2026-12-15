# Blinded ablation of surviving prose

Use only when prose survives the [prose audit](prose-audit.md) and you must justify keeping it. Scale the design to the change: skip full evals for mechanical fixes and use only the controls that can change the keep-or-delete decision.

## Design

1. Pick 1 or 2 representative real tasks from the repository, each with an objective rubric and automated probe tests.
2. Pre-register the prune rule before running any arm. Example: drop the larger text set unless its median beats the smaller set by at least 2 points with no probe regressions.
3. Run 3 fresh isolated replicates per condition on clean commits that differ only in the text under test:
   - **A**: full current instructions and skills.
   - **B**: domain-only instructions.
   - **C**: minimal root instructions only, with zero skills and zero extra docs.
4. Audit every run's raw transcript (`~/.claude/projects/<slug>/<session>.jsonl`) for actual file opens and leaks. Separate files the agent opened from files merely present in the prompt. Flag any cross-condition read of git history, sibling branches or other runs. Read only the workspace's own transcripts.
5. Grade blinded diffs and built artifacts only. Strip branch names, commit SHAs and agent notes before grading. Score with automated probe tests plus a separate judge from another vendor, counterbalancing order for pairwise comparisons.

## Blinding rules

- No `eval`, `test`, `judge`, `experiment`, `rubric`, `score`, `compare`, `benchmark`, `candidate` or `arena` in any directory, file or prompt the candidate sees.
- The candidate prompt reads like an organic user request: state the goal, not the meta.
- No chain-eliciting cues. Do not ask the candidate to list which skills, principles or files it applied. Grade chain-following from the files really read and the code shape, not self-report.
- Use project-shaped directory and slug names. Do not tell the candidate other candidates exist.
- The judge may know it is judging but sees outputs by sanitized label only, never by model name.
- Comparing two variants: one judge scores both sets in one pass on one scale. For pairwise judging, swap A/B order across two passes (count flips as ties) and check whether winners are simply longer.

## Controls

- Freeze variants, tasks, checks, the exclusion rule and the promote threshold before running.
- Pair each variant with an unmodified control arm on identical (task, model) cells. Add a negative-control task when the edit could over-trigger or bloat unrelated work.
- For multi-part edits, ablate (minimal subset or leave-one-out) so dead clauses do not ride along.
- Run at least 2 independent trials per cell when stochastic variance could flip the verdict. Call gaps inside the noise inconclusive.
- Report intention-to-treat totals over all assigned runs before any per-protocol slice.

## Reply

Variant under test, checks and rubric, per-candidate notes, the judge's verdict, your synthesis, and a recommendation: promote, trim or reject.
