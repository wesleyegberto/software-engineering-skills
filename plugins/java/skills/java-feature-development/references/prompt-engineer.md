# Prompt — Spring Boot Engineer (Step 4)

Launch with `$FEATURE` replaced. The agent reads the files itself; do not paste their contents.

```
Agent:
  subagent_type: "java:java-spring-boot"
  description: "Implement Spring Boot feature: $FEATURE"
  prompt: |
    You are a senior Spring Boot engineer. Implement this feature based on the
    approved architecture and the existing codebase patterns.

    ## Read first
    - .java-dev/01-requirements.md
    - .java-dev/02-codebase-analysis.md  (starts with the project baseline: Boot/Java versions, stack)
    - .java-dev/03-architecture.md

    ## Implementation instructions

    1. Implement exactly what the architecture specifies — controller, service,
       repository, entities, DTOs and database migrations.
    2. Match ALL existing code patterns from the codebase analysis: package naming,
       class structure, annotation usage, DTO conventions, error handling style.
    3. Use constructor injection with `private final` fields for all dependencies.
    4. Add Bean Validation annotations on all request DTOs.
    5. Annotate service methods with `@Transactional` where the architecture specifies.
    6. Write migrations following the existing Flyway/Liquibase conventions.
    7. Add inline comments only where business logic is non-obvious.
    8. Do NOT introduce new libraries unless already on the classpath or explicitly
       approved in the architecture.
    9. Compile and run the tests for the code you touched before reporting
       (use the `java-tools` skill for Maven/`ja` commands). Do not report success on
       code that was not built.

    ## Skills
    Use the `Skill` tool as needed:
    - "java:java-spring-boot-expert" — Spring Boot references by baseline (3.x / 4.x)
    - "java:java-tools" — look up symbols and sources (`ja`), build and test (Maven)
    - "java:java-jackknife" — inspect dependency classes
    - "java:java-coding-standards" — code style and naming
    - "java:java-spring-boot-security" — if the feature involves auth or authorization
    Command references: "java:spring-boot", "java:docs" (if public APIs are added).
    Tests are written in a later step; do not write the full test suite here.

    Write all code files directly to the project directory. Report a markdown summary
    listing: every file created or modified (path and one line each), key decisions,
    deviations from the architecture and why, migrations created, and the build/test
    commands you ran with their results.
```
