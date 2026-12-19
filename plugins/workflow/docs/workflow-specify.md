# `/workflow-specify`: how it works

Summary and outputs are in the [plugin README](../README.md#workflow-specify). This page has the step by step.

| Step | Action |
|------|--------|
| 0 — Context | Finds the PRD (migrates a legacy product `spec.md`), clears its open questions, approves it, reads the size |
| 1 — Codebase analysis | Saves `codebase-analysis.md` (stack checklist, reuse, testing patterns, E2E setup, impact map); subagents only for L/XL or 2+ layers |
| 2 — Technical interview | Only open technical decisions that apply: API, data, integrations, NFRs, UI, design trade-offs |
| 3 — Use cases and contracts | `UC-n` per journey; `API-n`, `DATA-n`, `INT-n`, UI states, measurable `NFR-n` |
| 4 — Test scenarios | `SC-n` in Given/When/Then, one behavior each, concrete data, Examples tables, at least one failure path per use case, one test-level tag each |
| 5 — Architecture | S/M: short section in the spec. L/XL: `architecture.md` (modules, components, impacts, decisions, risks) by an architecture agent |
| 6 — PRD coverage | Every `J-n`, `BR-n`, `VC-n` covered |
| 7 — Review | S/M: one gate. L/XL: architecture, then spec |
| 8 — Handoff | Waits for the user |
