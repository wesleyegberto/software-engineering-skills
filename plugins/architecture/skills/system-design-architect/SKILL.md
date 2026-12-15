---
name: system-design-architect
description: Design, review and document software and distributed-system architecture. Covers requirements and NFR gathering, choosing an architectural style (monolith, modular monolith, layered, microkernel, microservices, event-driven, serverless, SOA), architectural patterns (hexagonal, CQRS, event sourcing), database selection and scaling, caching, load balancing, back-of-the-envelope capacity estimation, reliability and operations, classic system designs (URL shortener, rate limiter, news feed, chat) and architecture review checklists. Use when the user mentions system design, architecture review, design pattern choice, scalability, high availability, "scale this", NFRs, trade-offs, or documenting an architecture. For data-intensive internals see architecture-data-system-design; for ADRs see architecture-decision-records; for stability patterns see devops:release-it.
license: MIT
metadata:
  author: Wesley Egberto
  version: "2.0.0"
  domain: api-architecture
  triggers: architecture, system design, design pattern, scalability, high availability, NFR, architecture review, hexagonal, CQRS, event sourcing, monolith, microservices, rate limiter, capacity estimation
  role: architect
  scope: design
  output-format: document
---

# System Design Architect

Single entry point for architecture work: new designs, style/pattern choices, reviews and capacity planning. Load only the references the task needs.

## Workflow

1. **Requirements first.** Functional requirements, NFRs (`references/nfr-checklist.md`), constraints (budget, team, timeline). Never propose architecture before scope and scale are agreed.
2. **Estimate.** QPS, storage, bandwidth (`references/estimation-numbers.md`). Round to orders of magnitude.
3. **Choose style and patterns** with the decision rules below.
4. **Design** high level, then deep-dive the 2-3 hardest components (`references/four-step-process.md`); write the result with `references/system-design-template.md`.
5. **Plan failure and operations**: failure modes, redundancy, deployment, observability (`references/reliability-operations.md`).
6. **Record decisions** as ADRs with the `architecture:architecture-decision-records` skill, then review with the checklist (`references/architecture-review-checklist.md`).

## Decision rules

| Situation | Choose | Why / caveat |
|-----------|--------|--------------|
| New project, simple domain, team < 10 | Monolith | Simple deploy and debugging |
| Growing complexity, team 5-20 | Modular monolith | Enforced module boundaries, single deploy; default before microservices |
| Complex domain, 20+ engineers, different scaling needs per part | Microservices | Pay with distributed-system and operational complexity |
| Variable load, event-driven, little ops capacity | Serverless | Auto-scale; cold starts and lock-in |
| Async decoupled workflows, high-throughput messaging | Event-driven | Eventual consistency, ordering, harder debugging |
| Plugin / product extensibility | Microkernel | |
| Data processing / ETL stages | Pipeline | |
| Business logic must be testable apart from infra | Hexagonal (ports and adapters) | Internal structure, combinable with any style |
| Read/write ratio heavily skewed, different read and write models | CQRS | Adds sync complexity; not for plain CRUD |
| Full audit trail, temporal queries | Event sourcing | See `architecture:event-store-design` |
| Simple CRUD app | Layered monolith | |

Always: scale vertically first, then read replicas and caching, shard last; every component redundant, no single point of failure; timeouts on every synchronous call; define cache invalidation before adding a cache; instrument metrics, logs and traces from day one.

## Reference guide

| Topic | Reference | Load when |
|-------|-----------|-----------|
| Architecture fundamentals, architect role, ARs, documentation (Architecture Haiku) | `references/fundamentals.md` | Framing architectural requirements, deciding what to document |
| NFR questions and targets, availability nines table | `references/nfr-checklist.md` | Gathering non-functional requirements |
| Design document template | `references/system-design-template.md` | Writing the architecture/design doc |
| Four-step process (scope, high-level, deep dive, wrap-up) | `references/four-step-process.md` | Running or structuring a system design |
| Capacity estimation | `references/estimation-numbers.md` | Sizing QPS, storage, bandwidth, availability |
| Monolithic styles (layered, pipeline, microkernel) | `references/architectural-styles-monolithic.md` | Comparing monolithic styles |
| Distributed styles (microservices, EDA, SOA) | `references/architectural-styles-distributed.md` | Comparing distributed styles |
| Patterns (hexagonal, CQRS, event sourcing, MVC) | `references/architectural-patterns.md` | Structuring a service or complex domain |
| Enterprise and integration patterns | `references/enterprise-patterns.md` | Domain logic / data source / integration approach |
| Database engine selection | `references/database-selection.md` | Picking relational vs document vs key-value vs time-series etc. |
| Database scaling | `references/database-scaling.md` | Replication, sharding, denormalization |
| Building blocks | `references/building-blocks.md` | DNS, CDN, load balancers, caches, queues, consistent hashing |
| Common designs | `references/common-designs.md` | URL shortener, rate limiter, feed, chat, autocomplete, crawler, ID generator |
| Reliability and operations | `references/reliability-operations.md` | Health checks, monitoring, deployment strategies, DR, autoscaling |
| Review checklist and red flags | `references/architecture-review-checklist.md` | Reviewing a design or a system design session |

## Scoring (reviews)

Rate a design 0-10: 10 means requirements and estimates are stated, appropriate building blocks are used, scaling and reliability are addressed, trade-offs are acknowledged. Give the score and the specific changes needed to reach 10.

## Common mistakes

| Mistake | Fix |
|---------|-----|
| Architecture before requirements | Write features, DAU, QPS, storage, latency and availability SLAs first |
| No estimation | Estimate QPS, storage, bandwidth before choosing components |
| Premature sharding or microservices | Vertical, replicas, cache, modular monolith first |
| Caching without invalidation | Define TTL and explicit invalidation on writes |
| Technology chosen without alternatives, cost or security review | Compare at least 2 options including operational cost; add security/threat notes; get stakeholder review before finalizing |
| Synchronous calls everywhere | Queue non-latency-critical paths; set timeouts |
| Hot key / celebrity shard | Detect, add secondary partitioning or local caches |
| Over-engineering for hypothetical scale | Design for the next order of magnitude, not three |
| No operational plan | Define monitoring, alerts, rollback before launch |

## Output

1. Requirements summary (functional and non-functional)
2. High-level diagram (Mermaid; for C4 levels use `architecture:c4-model`)
3. Key decisions with trade-offs (ADR format) and technology rationale
4. Scaling and failure-mode plan
5. Risks and mitigations

## Related skills

- `architecture:architecture-data-system-design` - storage engines, replication, partitioning, transactions
- `architecture:architecture-decision-records` - ADR template and log
- `architecture:microservices-architect` - decomposition and microservice patterns
- `architecture:cloud-architect` - provider-specific design
- `devops:release-it` - stability patterns

## See Also

| Need | Go to |
|---|---|
| Converge to the same state across retries and crashes | [idempotency-and-recovery.md](references/idempotency-and-recovery.md) |
| Model-check protocols and state machines | `project-verification` (formal checks) |
