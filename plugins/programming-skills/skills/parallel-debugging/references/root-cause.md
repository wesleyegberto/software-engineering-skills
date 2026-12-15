# Root cause and evidence-driven fixes

Fix the fault, not the place where it surfaced. The root cause is the first place the system did something it should not do, or failed to handle a state it should handle.

## Principles

- **Reproduce first.** Ask "why" until the answer is a wrong decision in the code. When stuck, instrument and read the actual state.
- **Ask whether the triggering state is legitimate.** If it is, handle it where the code broke. If it should never exist, a check there hides the bug, so find what produced it. Guards, retries, swallowed errors, clamped values and discarded state are the usual ways to hide a bug.
- **Fix the pattern, not the instance.** Find every place with the same fault.
- **Make the next one cheap.** If the deciding fact took a deep dig, propose the always-on signal (log, metric, assertion) that would have shown it at first look.

## Evidence-driven bug fix

Every shipped line traces to runtime evidence. A belt-and-suspenders change that "might help" is a hypothesis, not a fix, and does not ship. When evidence refutes a hypothesis, revert what it motivated. The smallest change the evidence justifies ships, nothing more.

1. **Reproduce it yourself** on the matching surface (the real app, CLI or service). Ask the user to reproduce only with a stated reason the surface cannot be reached. If it will not reproduce, synthesize the trigger, tighten conditions or instrument until it fires.
2. **Binary-search the cause.** List candidate hypotheses and rule them out until one survives. Each pass, take the split that cuts the most remaining problem space, get runtime evidence, eliminate. Check regression history in commits and PR discussions. Confirm the surviving mechanism with runtime evidence before planning the fix.
3. **Plan the fix.** If it crosses a function boundary, sketch the types and signatures first.
4. **Verify on the same surface.** The original repro now passes. "Inconclusive" or wrong-surface is not a pass. Unit tests show branch behavior, not bug absence.
5. **Stage commits** so the failing repro lands before the fix in history (see `tests-expert`, TDD iron laws, for the failing-test-first cadence and when to skip it).

Reply with what was broken, the root cause, the fix, and how you verified. Paste the failing-then-passing repro output verbatim.
