---
name: event-stream-projection-patterns
description: Build read models and projections from event streams. Use when implementing CQRS read sides, building materialized views, search indexes (Elasticsearch) or aggregates from events, running projections with checkpoints, catch-up and rebuilds, or optimizing query performance in event-sourced systems.
metadata:
  author: Wesley Egberto
  version: "1.0.0"
  domain: api-architecture
  triggers: projection, read model, CQRS read side, materialized view, checkpoint, rebuild
  role: architect
  scope: system-design
  output-format: architecture
---

# Projection Patterns

Build projections and read models for event-sourced systems. Related: `architecture:event-store-design` (the source of events).

## Architecture

Event store -> projector (handler logic, checkpoint) -> read model (tables, views, search index, cache). Each projection has a unique name, the list of event types it handles, and an `apply(event)` method; the projector tracks a checkpoint per projection.

## Projection types

| Type | Description | Use case |
|------|-------------|----------|
| Live | Real-time from a subscription | Current-state queries |
| Catch-up | Process historical events | Rebuilding read models |
| Persistent | Stores a checkpoint | Resume after restart |
| Inline | Same transaction as the write | Strong consistency |

## Reference guide

| Topic | Reference | Load when |
|-------|-----------|-----------|
| `Projection` base class, `Projector` loop with checkpoints and rebuild, order-summary state projection | `references/projector-and-read-models.md` | Starting a projection runner or a state-table read model |
| Elasticsearch search projection, daily-sales aggregate, multi-table transactional projection | `references/search-aggregate-multitable.md` | Search indexes, aggregates, multi-table read models |

## Rules

- Make projections idempotent (safe to replay); at-least-once delivery is the norm. Write the read-model change and the checkpoint in the same transaction when the read model is a database.
- Process events in order per stream; do not skip ordering to parallelize (parallelize across projections or partitions by stream).
- Store a checkpoint per projection; monitor lag and alert on delays.
- Design for rebuilds from day one: drop or version the read model, reset the checkpoint, replay; rebuild into a new table/index and switch (blue-green) to avoid downtime.
- Keep projections independent; one projection never reads another's table.
- Log and alert on handler failures; decide between retry, dead-letter and halt, rather than silently skipping.
- Denormalize for the query patterns; do not over-normalize read models.

## Resources

- CQRS pattern: https://learn.microsoft.com/en-us/azure/architecture/patterns/cqrs
- Projections: https://zimarev.com/blog/event-sourcing/projections/
