# Improvement loops

## One-off fix: perf issue

You own the measurement story. Tie every fix to a measurement. Do not read source instead of measuring.

1. Capture a baseline trace. Vet the baseline, and each later number, with the [benchmark checklist](benchmark-checklist.md).
2. Trace the code to ground hypotheses. Do not claim a performance ceiling without running it first. Try the performance mantras in order, cheapest first, and stop when an earlier one meets the target:
   1. Don't do it. Stop work whose result nothing uses.
   2. Do it, but don't do it again.
   3. Do it less.
   4. Do it later.
   5. Do it when they're not looking.
   6. Do it concurrently.
   7. Do it cheaper.
3. Plan the fix from the trace. If it crosses a function boundary, sketch the types and signatures first. Review the diff. Capture a post-fix trace. Verify each attempt before the next.
4. Compare the artifacts (JSON to sqlite, diff). "Inconclusive" or wrong-surface is not a pass. Flag it.
5. Cite the measurement in the PR.

Reply with: baseline number, post-fix number, delta, artifact path.

## Sustained improvement: hillclimb

You own the metric and the experiment's integrity. Core discipline: **one change, one measurement, keep or revert.**

1. **Ground the workload first.** Trace the target. Name the realistic workload dimensions that move the result (data size, history, state, concurrency) and pick a case that reproduces the complaint. If none does, fix the repro instead of hillclimbing. Fix one metric, the direction that counts as better, and a checkable stop predicate that pairs a target with a floor on attempts (for example "at least 50% better than baseline and at least 10 iterations") so a lucky early win cannot end the run.
2. **Build the measurement harness, prove its sensitivity, then freeze it.** Run contrasting workloads and confirm the target case reproduces the symptom while easier cases separate as expected. Vet the harness with the benchmark checklist and make it print its error count and a count of work done. Once frozen, one repeatable command emits the metric, sampled enough to clear the noise (median of N). Record the baseline and a green run of the regression gate before any change.
3. **Keep a decision log**, one row per attempt: id, hypothesis, change, before, after, delta, tests, verdict (kept or reverted), note. Keep it out of the tree. Read it before each attempt.
4. **Ground each hypothesis** in a specific mechanism ("defer X off the boot path because it blocks first paint"), not "try memoizing something". Order perf hypotheses by the mantras above.
5. **Loop, one hypothesis per iteration.** Measure before and after with the frozen harness and run the regression gate. Accept only when the metric moves past noise and the gate stays green. Otherwise revert in full. One commit per accepted fix, staging only the files you changed. Log the row either way. When several independent hypotheses are live, run them in parallel in separate worktrees.
6. **Push past the first plateau.** On several rejects in a row, pivot category, combine near-misses, re-read the source or try something more radical. Correctness and simplicity outrank the number: revert a win that breaks behavior, keep a simplification that holds the number.
7. **Stop** when the predicate is met, or when remaining ideas are marginal. Do not relax the predicate, and do not quit while cheap untried hypotheses remain.

Reply with: metric and target, baseline to final with percent delta, iterations (kept vs reverted), each accepted fix in one line, the decision log path and the best next idea.
