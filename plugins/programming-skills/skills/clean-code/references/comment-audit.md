# Comment audit

Audit comments in a scope (the files or diff the caller names, otherwise the current diff against the base branch including the working tree). A comment that explains a workaround is a design smell: the fix is to reshape the code so the behavior is obvious without prose.

## Steps

1. Run the `comment-auditor` agent on the scope. It reports only. It never edits application code.
2. Inspect its report and diff. Reject application-code edits, scope escapes, deletions of comments that match a keep exception, misstated `REFACTOR TARGET` reasons, and flags that treat intentional kept code as guilty. Flags about surprises in our own code stay actionable. A keep survives only with proof that it is about something we cannot change. Audit missed lint and type-check suppressions too. Suppressions that hide correctness or safety issues stay `REFACTOR TARGET`.
3. Before accepting thin `IMPORTANT` or `do not remove` kills or keeps, trace the named symbol or check its history (`git log -S`, blame, PR discussion). If a kill is ambiguous, do not restore. If a keep is refuted or still ambiguous, delete it.
4. Fix trivial accepted flags directly: delete a dead path, drop a parameter, use the real API. If a fix needs a new shape, sketch it first.
5. Implement the smallest root-cause fix in scope. Remove every named workaround. If the root cause is out of scope, land the smallest in-scope fix and report the rest open. Never bolt on a symptom guard.
6. For constraint comments (`do not remove`, `talk to X before changing`) about things we cannot change, offer the cheapest in-scope type, runtime check, test or CI lint, and wait for approval (see `encode-lessons-in-structure`). If approved, encode then delete. Otherwise delete the comment, report the constraint as open and sketch the out-of-scope work.

## Report

Deletion count, restored comments, reruns, sketches, fixes, encoding offers and encodings, unenforced constraints and other open work.

## Keep list

Legal headers, non-obvious behavior forced by an external dependency, platform or protocol we cannot reshape, formatter or tool directives, doc comments that define a public API contract, and issue or RFC links that explain a constraint code cannot express. See also [comments-formatting.md](comments-formatting.md) and `software-design-complexity` (comments as design).
