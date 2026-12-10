---
name: event-store-design
description: Design and implement event stores for event-sourced systems. Use when building event sourcing infrastructure, choosing event store technologies (EventStoreDB, PostgreSQL, Kafka, DynamoDB, Marten), designing stream and snapshot schemas, optimistic concurrency, subscriptions and checkpoints, or optimizing event storage, retrieval and scaling.
metadata:
  author: Wesley Egberto
  version: "1.0.0"
  domain: api-architecture
  triggers: event store, event sourcing, EventStoreDB, optimistic concurrency, event stream, snapshots
  role: architect
  scope: system-design
  output-format: architecture
---

# Event Store Design

Design event stores for event-sourced applications. Related: `architecture:event-stream-projection-patterns` (read side), `cqrs-implementation` and `saga-orchestration` when available.

## Requirements

| Requirement | Rule |
|-------------|------|
| Append-only | Events are immutable facts; never update or delete |
| Ordered | Per-stream order (version) and a global position for subscriptions |
| Versioned | Optimistic concurrency: append with the expected stream version, reject on mismatch |
| Subscriptions | Catch-up from a stored checkpoint, then live |
| Idempotent | Deduplicate by event id; handlers must tolerate redelivery |

Layout: one stream per aggregate (`Order-{uuid}`), a monotonically increasing global position across all streams, optional snapshots (stream_id, version, data) and a subscription checkpoint table.

## Technology choice

| Technology | Best for | Limitations |
|------------|----------|-------------|
| EventStoreDB | Pure event sourcing, built-in subscriptions and category projections | Single purpose |
| PostgreSQL | Existing Postgres stack, transactional outbox | You implement streams, subscriptions, checkpoints |
| Kafka | High-throughput streaming, fan-out | Poor per-stream reads and concurrency control; usually a transport, not the store |
| DynamoDB | Serverless, AWS-native | Query limits, global ordering needs a GSI; conditional writes for versioning |
| Marten | .NET | .NET specific |

## Reference guide

| Topic | Reference | Load when |
|-------|-----------|-----------|
| PostgreSQL schema (events, snapshots, checkpoints) and async Python store with concurrency check, read, subscribe | `references/postgresql-store.md` | Implementing a Postgres event store |
| EventStoreDB client usage and DynamoDB single-table store | `references/eventstoredb-dynamodb.md` | Using EventStoreDB or DynamoDB |

## Gotchas

- `global_position` from a sequence can commit out of order (a lower position becomes visible after a higher one); readers that checkpoint by position can skip events. Use a gap-safe strategy (transaction-id based reads, or delay and re-scan a window) for subscriptions on PostgreSQL.
- Always put the unique `(stream_id, version)` constraint in the database; the application-level version check alone races.
- Include correlation and causation ids in metadata; version event types from day one for schema evolution.
- Keep payloads small; index only for the real query patterns (stream, global position, type, time).
- Handle slow consumers and backpressure; snapshot long-lived aggregates rather than replaying thousands of events.

## Resources

- EventStoreDB: https://www.eventstore.com/
- Marten events: https://martendb.io/events/
- Event Sourcing pattern: https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing
