# Prose audit

Audit unstructured agent-facing text in scope, replace enforceable rules with executable code, types, lints or tests, and keep only prose that proves its value. Scope defaults to the repository root, or to the directories and files the caller names.

## 1. Inventory and classify

List every unstructured agent-facing file in scope: `AGENTS.md`, `CLAUDE.md`, `.claude/rules/**`, `.claude/skills/**`, `.cursor/rules/**`, and architecture or spec docs. For multi-file audits, record each file's byte size and the total before and after edits. Classify each individual claim, not only whole files, as one of:

- restates code or types;
- mechanically enforceable;
- irreducible judgment call.

## 2. Enforce first and delete dead prose

Apply this skill's core workflow before ablating any prose.

1. Delete claims that restate code, types, package scripts, or rules an existing linter or compiler check already enforces.
2. Convert remaining mechanically enforceable claims into types, typed APIs, lints whose error messages name the replacement, or tests. Verify each new check fails on a real violation, then delete the replaced prose completely. Never leave duplicate prose beside the check.
3. Never delete an operational, runtime or security rule based on a speculative sketch for code you did not inspect or edit. Keep operational, risk and policy guardrails until real enforcing code exists and passes verification.
4. Shrink always-on root files such as `AGENTS.md` and `CLAUDE.md` to concise survivors that checks cannot catch. Keep task-specific judgment calls in on-demand skills or path-scoped rules instead of always-on root files.

If zero prose survives step 2, or the only survivors are short unencodable operational or policy guardrails, stop here and reply concisely without an ablation section. When the caller only asked for an audit across multiple docs, close with a pointer to [blinded-ablation.md](blinded-ablation.md) for the surviving prose instead of padding the reply with an unrun plan.

## 3. Report, prune by the rule and encode failures

1. Report the scorecard with medians, replicate spreads, probe pass rates and byte sizes before and after (when an ablation ran).
2. List every doc and skill that was never opened, every leak or blinding defect, and every case where extra text helped or hurt.
3. Delete every doc, rule or skill that fails the pre-registered prune rule. Never rationalize keeping prose that missed the bar.
4. Convert every recurring failure mode seen across replicates into a test, type or lint instead of adding new prose.
