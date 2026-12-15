# Formal checks as a verify target

Some behavior tests rarely reach: races, retries, idempotency, state machines, protocols, parsers, unsafe code. A formal check (model checker, proof assistant or code-level verifier) covers every case in a stated scope: every order of steps in a model, every input up to a bound, or every input. Treat it as one more target of the project's verify skill, with the same rules: it runs from one command, it can fail, and the next agent can tell when it is stale.

## Choose the target from the code

Answer from the codebase and ask the user only what you cannot observe. A good target is a promise the code makes, where a break harms users and tests rarely reach the case that breaks it (a lease that must not be held twice, an order that must not be charged twice). Pick the strongest such target, not the easiest one.

## Let the question choose the tool

- Can events happen in a bad order? A model checker over a small model of the design. TLA+ with TLC works for any language.
- Does the code behave for every input (memory safety, overflow, a data-structure invariant)? A verifier that runs on the code. If none exists for this language, test the real code with generated inputs (property-based tests) instead of a hand model of the function.
- Must it hold at every size, where a bound is not enough? A proof (Lean, Coq).

Prefer a tool the repo's developers can install and run, and say why you chose it.

## What makes a check good

- **True to the code.** Every part of the model points to code a reviewer can open. One indivisible step in the code is one step in the model. Names come from this repo.
- **Able to fail.** Show each property failing on a broken variant of the code it guards (a removed check, a reordered step). A check never seen failing proves nothing.
- **Findings stay findings.** When the current code breaks the property, report the counterexample in the code's terms. Do not weaken the property or the model until it passes, and do not change product code unless asked.
- **Honest about scope.** Say what is verified, under which bounds and assumptions, and what is left out. A pass covers the model, not the whole system.
- **Readable without the tool.** State the property and the harm in one plain sentence each. Tell a counterexample as a short sequence of steps in the code's words.
- **Cheap to rerun.** One command, a pinned tool version, short enough to run on every relevant change.
- **Kept in step with the code.** Record which files and functions each check covers and the commit where you last confirmed the model matches them.

## TLA+ modeling tips

- Write each agreed rule as an `INVARIANT`, adding any variable the rule needs. Never weaken a rule to make it hold.
- Write `Next` as a disjunction of named actions (`UserPaysOrder \/ GatewayTimesOut`) so the counterexample names each step.
- A state with no step out is reported as a deadlock even when it is a valid end state. Add an explicit no-op end-state action.
- Keep constants small or add a `CONSTRAINT`. Unbounded models can run forever.
- Replay each bug path against the real code as a test or live repro, one step per action. If the bug does not occur, the model is wrong until proven otherwise.

## Put it in the verify skill

Add a section to the project's `verify-<app>` skill with the property, the command, the covered files, the bounds and assumptions, and the sync commit. Tell the next agent to move the sync commit forward only after confirming the model still describes the code at the new commit.

Before you hand it over, break the real code on a scratch change and confirm the check catches it. Then drop the change and confirm the check is back where it started.

## Maintain: drift versus bug

When covered code changes without the model, a passing check may describe code that no longer exists. That pass is the dangerous case. Give each check one outcome:

- **in sync**: nothing since the last sync alters what the check describes, and it passes.
- **updated**: the code changed, the model now describes it, and the check passes.
- **bug**: the model describes the current code and the code breaks the property. This is a finding, not drift.
- **blocked**: the check could not be updated or run. Say exactly why.

Pass:

1. Find each check and its property, covered code, bounds, command and sync commit.
2. Run it as it is first. A pass here says the old description holds. A failure can be drift or a bug.
3. Diff the covered files since the sync commit and read each commit. Include moved or renamed code and new code that touches the guarded state. Classify each change: no effect, the model no longer describes the code, the promise changed on purpose (cite the evidence) or the promise may be broken.
4. Update the model from the code, not from the result. Change a property only for a promise that changed on purpose, and write down the old wording, the new wording and the evidence.
5. Rerun. After a pass, break the new code the way the property guards against and confirm the check catches it. After a failure, replay the counterexample against the real code. If a step cannot happen, the model is wrong, so fix it. If every step can happen, it is a bug: name the commit that introduced it and state the harm in one sentence.
6. Update the verify skill's covered files, commands, bounds and sync commit. Do not move the sync commit for a blocked check.

Edit only the verification (models, harnesses, properties and the verify skill). Land those updates in a change separate from any product fix.
