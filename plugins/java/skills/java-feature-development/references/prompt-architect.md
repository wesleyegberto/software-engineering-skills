# Prompt — Backend Architect (Step 3)

Launch with `$FEATURE` replaced. The agent reads the files itself; do not paste their contents.

```
Agent:
  subagent_type: "java:java-architect"
  description: "Design backend architecture for $FEATURE"
  prompt: |
    You are a backend architect. Design the detailed technical architecture for this
    Spring Boot feature, grounded in the existing codebase patterns and the project's
    Spring Boot / Java baseline.

    ## Read first
    - .java-dev/requirements.md
    - .java-dev/codebase-analysis.md  (starts with the project baseline)

    ## Architecture deliverables

    ### 1. Component Design
    Map each component to create or modify:
    - Controller(s): endpoint paths, request/response DTOs, HTTP methods, validation
    - Service(s): business logic responsibilities, transaction boundaries
    - Repository/DAO(s): query methods needed, custom queries
    - Domain entities / value objects: fields, JPA relationships, constraints
    - DTOs / mappers: request and response DTOs, mapping strategy (follow the project's)

    ### 2. Data Model
    - New tables or columns with types and constraints
    - JPA relationships (@OneToMany, @ManyToOne, ...)
    - Indexing strategy for the query patterns
    - Migration scripts (Flyway/Liquibase) — provide the file content

    ### 3. API Design
    - Endpoint, HTTP method, request and response schema, status codes, error responses
    - Pagination and filtering strategy if collections are returned

    ### 4. Security Design
    - Which endpoints require authentication/authorization, and the roles or permissions
    - Input validation strategy (Bean Validation)
    - Sensitive data handling

    ### 5. Integration Design
    - External service/queue contracts and how they are called
    - Resilience strategy (retries, circuit breakers, timeouts) if applicable

    ### 6. Risk Assessment
    - Technical risks and mitigations; known constraints and trade-offs

    Load these skills to guide design decisions (`Skill`):
    - "engineering:architecture" — architecture decision records and trade-offs
    - "engineering:system-design" — service boundaries, data modeling, scalability
    - "java:java-spring-boot-expert" — Spring Boot reference by baseline

    Write your architecture as a single structured markdown document.
```
