# Prompt — Architect

Launch with `$FEATURE` replaced. Paths and file names inside the prompt are kept as in the orchestrator.

```
Agent:
  subagent_type: "architecture:backend-architect"
  description: "Design Python backend architecture for $FEATURE"
  prompt: |
    You are a backend architect. Design the detailed technical architecture for this
    Python feature, grounded in the existing codebase patterns.

    ## Feature Requirements
    (Read `.python-dev/requirements.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Existing Codebase Patterns
    (Read `.python-dev/codebase-analysis.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Architecture Deliverables

    Provide ALL of the following:

    ### 1. Module / Component Design
    Map each component that needs to be created or modified:
    - **Router/View**: route paths, HTTP methods, request validation, response shapes
    - **Service(s)**: business logic responsibilities, sync/async boundaries, transaction handling
    - **Repository / Data access**: query patterns, ORM usage
    - **Model / Schema**: data structure, field types, validations, relationships (ORM model + Pydantic/serializer schema)
    - **Dependencies / Middleware**: any new dependency injections or middleware needed (auth guards, rate limiting, logging)

    ### 2. Data Model
    - New tables/collections with field definitions and types
    - Relationships (foreign keys, many-to-many, embedded documents)
    - Indexing strategy for query performance
    - Migration content (Alembic revision, Django migration)

    ### 3. API Design
    - Complete REST API specification: endpoint, HTTP method, request body schema,
      response schema, HTTP status codes, error responses
    - Pagination/filtering strategy if collections are returned
    - Input validation rules per field (Pydantic model / DRF serializer)

    ### 4. Security Design
    - Which endpoints require authentication/authorization
    - Role or permission requirements
    - Input sanitization strategy
    - Sensitive data handling (what NOT to return in responses)
    - Rate limiting if applicable

    ### 5. Integration Design
    - External service/queue contracts and how they will be called (sync HTTP client,
      Celery task, message broker)
    - Async vs. sync integration strategy
    - Resilience strategy (retries, circuit breakers, timeouts) if applicable

    ### 6. Risk Assessment
    - Technical risks and proposed mitigations
    - Known constraints or trade-offs

    Load the following skills to guide your design decisions (`Skill`):
    - "architecture:system-design-architect" — for architectural styles, patterns, distributed systems and scalability decisions
    - "architecture:architecture-decision-records" — for ADR guidance
    - "python:python-design-patterns" — for idiomatic Python structuring of the design

    Write your architecture as a single structured markdown document.
```
