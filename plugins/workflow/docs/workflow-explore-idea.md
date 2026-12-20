# `/workflow-explore-idea`: how it works

Summary and outputs are in the [plugin README](../README.md#workflow-explore-idea). This page has the step by step.

It is the first step of the feature flow (idea, PRD, spec, plan, implementation, verification). It writes the product view only. Endpoints, data, modules and test scenarios belong to `/workflow-specify`.

| Step | Action |
|------|--------|
| 0 — Source, size and folder | Locates the feature folder (continues from an existing `prd.md`), calls `/workflow-intake` when you start from a Jira issue, file or pasted text, and rates the size. For XS/S it offers `/workflow-quick-fix` |
| 1 — Context | A short look at `docs/business/index.md`, `docs/project/index.md`, similar features and existing business rules, before asking anything the docs already answer. It writes no analysis file |
| 2 — Interview | Builds a draft of the PRD maturity checklist from what is known and asks only about the open items. Independent questions go together (up to 4 per call). Each product decision comes with a recommendation |
| 3 — Save | Writes `.specs/features/<folder>/prd.md` with `status: draft`, with ids `J-n`, `BR-n` and `VC-n` |
| 4 — Hand off | Prints the path and the next command, then waits. It never starts `/workflow-specify` on its own |

## Interview themes

| Theme | What it settles |
|-------|-----------------|
| Problem | The pain, for whom, and the cost of not solving it. No solution talk until this is clear |
| Users and journeys | Who does what, what starts each journey, what the actor gets. 3 to 7 steps, no screens or endpoints |
| Rules and validation | Business rules that constrain the journeys, and how the requester will tell each journey is done |
| Solution | How it addresses the problem, alternatives ruled out, non-negotiables |
| Constraints and risks | Systems and teams involved, the most critical risk, time, cost and scope limits |
| Success | The metric that shows the idea worked, and the smallest scope worth delivering |

## Rules for the PRD

- Every journey has at least one validation criterion, linked with `← J-n`.
- Validation criteria are checkable from outside ("an order above X is rejected with ..."), never "works correctly". Criteria imported from a source stay verbatim, marked `(source: ...)`.
- No endpoints, tables, classes or file paths in the product sections. Technical input goes under "Technical Notes" for the spec.
- "Open Questions" must be empty, or deferred by you, before the hand off.
- Size M keeps the PRD to half a page and usually needs 3 to 5 questions. The interview stops as soon as the checklist is complete.

For a vague idea, the skill can also use [`sharpen-and-reframe.md`](../skills/workflow-explore-idea/references/sharpen-and-reframe.md) to deepen the problem and borrow the expert vocabulary.
