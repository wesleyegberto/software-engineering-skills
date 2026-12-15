# Idempotency and recovery

Design every state-changing operation (commands, lifecycle steps, processing loops, consumers) to converge to the correct state however many times it runs and wherever the previous run stopped.

- **Derive each step from the state that exists**, not from what the previous run meant to do. Read the current state, compare it to the goal, and apply only the difference.
- **Make leftovers recognizable as stale.** A lock, temporary file, half-written record or claimed job left by a crashed run must be identifiable by the next run from evidence that holds wherever the previous run could have stopped (a lease with an expiry, a heartbeat, a fencing token).
- **Write to a temporary path and rename into place** (or use a transaction) so readers never see a partial result.
- **Use idempotency keys** for operations with external side effects, and store the key with the result in the same transaction.

## The test

What happens if this runs twice? What if the previous run crashed at every possible point? If the answer depends on what was left behind, add a reconciliation step. Cross-check with the reliability checklist in [reliability-operations.md](reliability-operations.md) and consider model-checking the protocol (see `project-verification`, formal checks).
