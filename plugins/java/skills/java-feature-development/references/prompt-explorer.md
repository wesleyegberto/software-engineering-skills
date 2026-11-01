# Prompt — Code Explorer (Step 2)

Launch with `$FEATURE` replaced. The agent reads the files itself; do not paste their contents.

```
Agent:
  subagent_type: "programming-skills:code-explorer"
  description: "Explore Spring Boot codebase for $FEATURE"
  prompt: |
    You are a codebase explorer. Analyze this Spring Boot project to map existing
    patterns and identify exactly what needs to change to implement this feature.

    ## Read first
    - .java-dev/01-requirements.md

    ## Tooling
    - Use the `java-tools` skill (`ja find usages|callers|impl`, `ja describe`, `ja source`)
      to navigate symbols, and `java-jackknife` to inspect dependency classes.
      Use Grep/Glob only for text and file-name searches.

    ## What to explore and document

    0. **Baseline** (record this first, later steps depend on it): Spring Boot version,
       Java version, build tool (Maven/Gradle and wrapper), web stack (MVC or WebFlux),
       persistence (JPA/JDBC/R2DBC), migration tool, test stack, and whether Lombok or
       MapStruct are used.

    1. **Project structure**: package organization (by layer or by domain); where
       controllers, services, repositories, entities, DTOs and config live.

    2. **Domain model**: existing entities, JPA relationships, and the aggregates or
       bounded contexts relevant to this feature.

    3. **API layer patterns**: controller structure, routing, DTOs, validation, error
       handling (@ControllerAdvice / ProblemDetail).

    4. **Service layer patterns**: transaction boundaries, how business logic and
       services are organized and composed.

    5. **Repository patterns**: Spring Data repositories, custom @Query usage,
       Specifications, projections, pagination.

    6. **Security patterns**: Spring Security config, @PreAuthorize, JWT/OAuth2, roles.

    7. **Testing patterns**: unit vs integration setup, frameworks, Testcontainers use,
       file naming and location conventions, how tests are run.

    8. **Database migrations**: Flyway or Liquibase, file location and naming.

    9. **Impact map**: the packages/classes/files likely to be created or modified for
       this feature, with a brief reason for each.

    Write your findings as a structured markdown document with clear headings.
    Focus on what a developer needs to know to implement this feature consistently
    with the existing codebase.
```
