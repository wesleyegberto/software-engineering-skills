---
name: parallel-feature-development
description: Coordinates parallel feature development across multiple agents with file ownership, interface contracts, conflict avoidance and integration/merge strategies. Use when decomposing a feature into parallel work streams, assigning file ownership to agents, choosing vertical slice vs horizontal layer, or integrating the results (used by /workflow-implement when running stories of a tier in parallel).
metadata:
  author: Wesley Egberto
  version: "1.1.0"
  scope: workflow
---

# Parallel Feature Development

Decompose a feature into work streams that agents can build at the same time without touching the same files, then integrate the results. "Owner" means the agent that is the only one allowed to edit a file; "orchestrator" is whoever spawns and integrates the agents (lead agent or `/workflow-implement`).

## Cardinal rule

**One owner per file.** No file is assigned to two agents. Everything below serves this rule.

## Planning Progress

```
- [ ] 1. Map every file to create or modify
- [ ] 2. Group into cohesive clusters (strategy below)
- [ ] 3. Assign one owner per cluster; no file in two clusters
- [ ] 4. Define interface contracts for every cluster boundary
- [ ] 5. Choose the integration pattern
- [ ] 6. Spawn, then verify the integration (checklist in references/merge-strategies.md)
```

Per-project ownership layouts and the decision process: [references/file-ownership.md](references/file-ownership.md).

## Ownership strategy

| Strategy | Assign by | Fits |
|----------|-----------|------|
| Directory | `src/components/auth/` vs `src/api/auth/` | Well-organized codebases with clear directory boundaries |
| Module | Authentication vs authorization (may span directories) | Feature-oriented or domain-driven architectures |
| Layer | UI vs services vs data layer | Traditional layered/MVC architectures |

## Shared files

If a file truly needs changes from several agents: (1) split it, extracting the shared concern into its own file; otherwise (2) designate one owner, and the others send it specific change requests; as a last resort (3) run the agents sequentially. Never edit simultaneously.

## Interface contracts

Define boundaries **before** spawning. A contract file (types, function signatures, request/response shapes, event names and payloads) is owned by the orchestrator and read-only for the agents; both sides import it and neither edits it.

```typescript
// src/types/auth-contract.ts (owned by the orchestrator, read-only for agents)
export interface AuthResponse { token: string; user: UserProfile; expiresAt: number }
export interface AuthService {
  login(email: string, password: string): Promise<AuthResponse>;
}
```

If the code disagrees with the contract, the code is wrong.

## Integration pattern

| Pattern | Each agent builds | Pros | Cons |
|---------|-------------------|------|------|
| Vertical slice | One capability end to end (UI + API + tests) | Independently testable, minimal integration | May duplicate shared utilities; hard with tightly coupled features |
| Horizontal layer | One layer across all capabilities | Consistent patterns per layer | More integration points; later layers depend on earlier ones |
| Hybrid (default) | Slices for independent capabilities, plus one agent for shared infrastructure (middleware, utils, types) | Fits most real features | Needs clear ownership of the shared part |

Prefer vertical slices for independent stories. Build shared infrastructure first or in parallel with a contract.

## Branching

Single feature branch with strict ownership is enough for 2 to 3 agents. Use a sub-branch per agent, merged by the orchestrator in dependency order (foundation → dependents → integration), for 4+ agents or overlapping concerns. Details and trunk-based option: [references/merge-strategies.md](references/merge-strategies.md).

## After the agents finish

Run the integration checklist (build, type check, lint, tests, contract vs implementation) from [references/merge-strategies.md](references/merge-strategies.md). If it fails, fix and re-run the checklist; do not declare the integration done until it passes.

## See Also

| Need | Go to |
|---|---|
| Slices, races and competing candidates when the fan-out is not a feature split | `fan-out-patterns` |
| Write the recipe once before fanning out | `build-the-lever` |
