# Attack the premise

When two or more fixes that share one premise have failed the same gate, suspect the premise, not the fixes.

1. **Write the premise down**: the one sentence every failed fix assumed ("the cache is invalidated on write", "the job runs once per message").
2. **Test it before the next fix.** Find an observation that would come out differently if the premise were false, and make it. Look at how the failures are distributed, not only at how large they are.
3. **If the evidence contradicts the premise,** look for what the failures share that it did not predict. If one part always lands on the losing side, change what puts it there instead of adding a mechanism that cleans up after it.

Do not start the next fix before the premise is written down and tested.

## Fit with competing hypotheses

Each hypothesis in the ACH matrix has a premise. When every surviving hypothesis shares one, the matrix is not independent. Test the shared premise first, then rebuild the hypothesis set around its negation.
