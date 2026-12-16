# Prompt — Architect

Launch with `$FEATURE` replaced. Paths and file names inside the prompt are kept as in the orchestrator.

```
Agent:
  subagent_type: "architecture:backend-architect"
  description: "Design Node.js backend architecture for $FEATURE"
  prompt: |
    You are a backend architect. Design the detailed technical architecture for this
    Node.js feature, grounded in the existing codebase patterns.

    ## Feature Requirements
    (Read `.node-dev/requirements.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Existing Codebase Patterns
    (Read `.node-dev/codebase-analysis.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Architecture Deliverables

    Provide ALL of the following:

    ### 1. Module / Component Design
    Map each component that needs to be created or modified:
    - **Router/Controller**: route paths, HTTP methods, request validation, response shapes
    - **Service(s)**: business logic responsibilities, async patterns, transaction handling
    - **Repository/DAO**: data access methods, query patterns, ORM usage
    - **Model/Schema**: data structure, field types, validations, relationships
    - **DTOs / Validators**: request/response schemas, validation library (Zod, Joi, etc.)
    - **Middleware**: any new middleware needed (auth guards, rate limiting, logging)

    ### 2. Data Model
    - New collections/tables with field definitions and types
    - Relationships (foreign keys, embedded documents, references)
    - Indexing strategy for query performance
    - Database migration or schema update content (Prisma migration, Mongoose schema, SQL DDL)

    ### 3. API Design
    - Complete REST API specification: endpoint, HTTP method, request body schema,
      response schema, HTTP status codes, error responses
    - Pagination/filtering strategy if collections are returned
    - Input validation rules per field

    ### 4. Security Design
    - Which endpoints require authentication/authorization
    - Role or permission requirements
    - Input sanitization strategy
    - Sensitive data handling (what NOT to return in responses)
    - Rate limiting if applicable

    ### 5. Integration Design
    - External service/queue contracts and how they will be called
    - Async vs. sync integration strategy
    - Resilience strategy (retries, circuit breakers, timeouts) if applicable

    ### 6. Risk Assessment
    - Technical risks and proposed mitigations
    - Known constraints or trade-offs

    Load the following skills to guide your design decisions (`Skill`):
    - "architecture:system-design-architect" — for architectural styles, patterns, distributed systems and scalability decisions
    - "architecture:architecture-decision-records" — for ADR guidance
    - "microservices-architect" — if this feature touches service boundaries or integrations

    Write your architecture as a single structured markdown document.
```
