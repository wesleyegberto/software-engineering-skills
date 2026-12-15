---
name: performance-measurement
description: Vet a performance number before you report or act on it, and run sustained measured improvement loops. Names the limiter, rules out that the number measured something other than the work, requires repeated alternating runs, and ties every fix to a before and after measurement. Use when you run a benchmark, report a speedup or regression, compare libraries or configs, hillclimb a metric, or diagnose a leak, CPU spin or slow trace.
metadata:
  scope: optimization
  author: Lauren Tan (pstack)
  source: https://github.com/cursor/plugins/tree/main/pstack/skills/benchmark-checklist
  version: "1.0.0"
---

# Performance Measurement

A number you cannot explain is a guess. Before you trust, report or act on a measured number (a speedup, regression, throughput, latency or eval result), find what limits it and rule out that it measured something else.

## When to Use This Skill

- You are about to report a before and after, or claim a regression.
- You choose a library, config or implementation based on a benchmark.
- You build a harness for sustained improvement of one metric.
- You diagnose a live symptom (leak, idle CPU spin, glitch) or a captured artifact (cpuprofile, trace, spindump, heap snapshot).

## Core Workflow

1. **Write the decision before you run.** Name the result that would change it and the noise floor. Stop when run-to-run spread is larger than the effect.
2. **Write the claim you expect to make**, in the words you would ship ("export is 30% faster at p50 on the 60k-row dataset"). The checklist tests that sentence.
3. **Run the checklist** in [references/benchmark-checklist.md](references/benchmark-checklist.md): limiter, tuning, limits, errors, reproducibility, relevance, and whether the work happened.
4. **Plan the fix from the measurement.** Try the cheapest mantra first (see [references/improvement-loops.md](references/improvement-loops.md)).
5. **Report** the verdict first, then the number with unit, run count, range and limiter. "Inconclusive" is a valid verdict when you cannot name the limiter, a side ran untuned, or errors and work done were not checked.

## Ask "why not double?"

Name the resource or code path that bounds the result, from a profile or counters taken during a run. A guess from reading the code is not a limiter. Keep the run count, the spread and the limiter with the number.

For an eval result, ask whether every run did the task, whether the gap holds across trials and models, and whether the scenario matters.

## Modes

| Request | Reference |
|---|---|
| Vet a benchmark or number | [benchmark-checklist.md](references/benchmark-checklist.md) |
| Fix a measured slowness, or climb a metric against a target | [improvement-loops.md](references/improvement-loops.md) |
| Diagnose a live process or a captured artifact | [forensics.md](references/forensics.md) |

## Constraints

- Never claim a win from code inspection.
- One change, one measurement, keep or revert. Never stack untested changes.
- A quick ballpark the user asked for needs one run, but still check errors and whether the work happened, and say it is one run.

## Related Skills

- `coding-discipline` for the verify-before-done habit.
- `build-the-lever` for the frozen, rerunnable harness.
- `python-performance-optimization` and `java-performance` for stack-specific tuning.
