# `/workflow-plan`: how it works

Summary and outputs are in the [plugin README](../README.md#workflow-plan). This page has the step by step.

| Step | Action |
|------|--------|
| 0 — Context | Locates the spec, clears its open questions, approves it, reads the size |
| 1 — Codebase analysis | Reuses `codebase-analysis.md`; explores only what planning needs |
| 2 — Technical enablers | Infrastructure prerequisites (including an E2E setup when the spec needs one) |
| 3 — User stories | INVEST, P0/P1/P2, Fibonacci estimate; acceptance criteria are the ids of the spec scenarios the story delivers (no copied steps); each scenario in exactly one unit |
| 4 — Spec coverage | Every `SC-n`, `API-n`, `DATA-n`, `INT-n`, `NFR-n` assigned to a unit; cross-cutting requirements get an explicit owner |
| 5 — Review | One gate: breakdown, coverage, scenarios per tag, delivery risks |
| 6 — Save | `plan.md` (the Definition of Done is global, in `workflow-implement/references/quality.md`) |
| 7 — Handoff | Waits for the user |
