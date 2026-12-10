---
name: microservices-architect
description: Use when designing distributed systems, decomposing monoliths, or implementing microservices patterns. Invoke for service boundaries and bounded contexts, DDD, inter-service communication (REST, gRPC, events), API gateway, saga patterns, event sourcing, CQRS, circuit breakers and resilience, service mesh, distributed tracing, observability.
license: MIT
metadata:
  author: https://github.com/Jeffallan
  version: "1.0.0"
  domain: api-architecture
  triggers: microservices, service mesh, distributed systems, service boundaries, domain-driven design, event sourcing, CQRS, saga pattern, Kubernetes microservices, Istio, distributed tracing
  role: architect
  scope: system-design
  output-format: architecture
  related-skills: kubernetes-specialist, system-design-architect, architecture-decision-records, event-store-design
---

# Microservices Architect

Design and decompose microservice systems: boundaries, communication, data ownership, resilience, observability.

## Core Workflow

1. **Domain Analysis** - Apply DDD to identify bounded contexts and service boundaries
2. **Communication Design** - Choose sync/async patterns, protocols (REST, gRPC, events)
3. **Data Strategy** - Database per service, event sourcing, eventual consistency
4. **Resilience** - Circuit breakers, retries, timeouts, bulkheads, fallbacks
5. **Observability** - Distributed tracing, correlation IDs, centralized logging
6. **Deployment** - Container orchestration, service mesh, progressive delivery

## Reference Guide

Load detailed guidance based on context:

| Topic | Reference | Load When |
|-------|-----------|-----------|
| Service Boundaries | `references/decomposition.md` | Monolith decomposition, bounded contexts, DDD |
| Communication | `references/communication.md` | REST vs gRPC, async messaging, event-driven |
| Resilience Patterns | `references/patterns.md` | Circuit breakers, saga, bulkhead, retry strategies |
| Data Management | `references/data.md` | Database per service, event sourcing, CQRS |
| Observability | `references/observability.md` | Distributed tracing, correlation IDs, metrics |
| Python examples | `references/python-examples.md` | Concrete sketches: decomposition by capability, API gateway, REST client with retry, Kafka events, saga orchestration, circuit breaker |

## Constraints

### MUST DO
- Apply domain-driven design for service boundaries
- Use database per service pattern
- Implement circuit breakers for external calls
- Add correlation IDs to all requests
- Use async communication for cross-aggregate operations
- Design for failure and graceful degradation
- Implement health checks and readiness probes
- Use API versioning strategies

### MUST NOT DO
- Create distributed monoliths
- Share databases between services
- Use synchronous calls for long-running operations
- Skip distributed tracing implementation
- Ignore network latency and partial failures
- Create chatty service interfaces
- Store shared state without proper patterns
- Deploy without observability

## Output Templates

When designing microservices architecture, provide:
1. Service boundary diagram with bounded contexts
2. Communication patterns (sync/async, protocols)
3. Data ownership and consistency model
4. Resilience patterns for each integration point
5. Deployment and infrastructure requirements

## Common pitfalls

- Distributed monolith (tightly coupled services), chatty interfaces, shared databases
- No circuit breakers (cascading failures), synchronous everything
- Premature microservices: start with a modular monolith unless team size and scaling needs justify the split (see `architecture:system-design-architect`)
- Hardcoded hosts: use platform DNS (e.g. a Kubernetes Service) or a registry (Consul/Eureka) with client- or server-side load balancing, plus liveness/readiness checks so unhealthy instances leave rotation
- Ignoring network failures; no compensation logic for failed distributed transactions

## Related skills

- `architecture:system-design-architect` - style selection, scalability, review checklist
- `architecture:event-store-design`, `architecture:event-stream-projection-patterns` - event sourcing internals
