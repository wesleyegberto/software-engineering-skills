# Correct workflow

The operator keeps correcting agents in this repo for the same mistakes. Change the repo so the next agent cannot make them.

## Find the mistake classes

Read recent commits, reverts, review comments, agent instruction files and comments that explain workarounds. Group the mistakes into classes. A class counts once it has happened twice.

## Fix each class at the highest level that works

1. **Eliminate it with architecture.** Give each piece of state one owner and each task one supported way. Hide internals so the wrong import fails. Replace hand-synced lists with one source of truth. Delete old ways and dead code an agent would copy.
2. **Enforce it with types so the bad state cannot be written.** If bad code still compiles, add a lint or CI check whose error names the file, type or function to use instead. If the pattern is already common, fail only when a change adds more.
3. **Test the behavior.** Fix or delete any test that still passes when the behavior it checks breaks, or that fails when only the internals change.
4. **Write docs or agent rules last, only for judgment calls.** Nothing fails when an agent skips them.

## Fix and prove

Fix the most frequent classes now, one commit each. Prove each new check fails on a real past mistake. Run the same command locally and in CI. Exceptions go on the offending line with a reason, an expiry date and a human's approval.

## Keep the rule table

Keep a table in the agent instruction file that pairs each rule with what enforces it. When the operator corrects you, fix the mistake and add the rule. If the rule was already there and nothing enforces it, that is a repeat, so fix it at the highest level in the same change. Drop a rule once its mistake cannot happen.

Example table:

| Rule | Enforced by |
|---|---|
| Use `Money`, never `double`, for amounts | `Money` type plus an ArchUnit rule that bans `double` in `domain..` |
| Never call the payment gateway outside `PaymentPort` | Package-private visibility plus a dependency-cruiser rule |
| Name migrations `V<n>__<verb>_<object>.sql` | CI script `scripts/check-migrations.sh` |

## Reply

Each class with its evidence, the level you picked, and why a higher level did not work.
