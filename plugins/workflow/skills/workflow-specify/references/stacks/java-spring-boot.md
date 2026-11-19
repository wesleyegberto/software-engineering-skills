# Java / Spring Boot exploration checklist

Exploration checklist for `/workflow-specify` (Step 1) and `/workflow-plan` (Step 1, gaps only). For each point, record in `codebase-analysis.md` what the project does today, in one or two lines with an example location. Skip points that do not apply to the feature.

1. **Structure:** package organization (by layer or by domain); where controllers, services, repositories, entities, DTOs and config live.
2. **Domain model:** entities and JPA relationships; aggregates or bounded contexts relevant to the feature.
3. **API layer:** `@RestController` conventions, routing, DTOs, validation annotations, error handling (`@ControllerAdvice`).
4. **Service layer:** transaction boundaries (`@Transactional`), business logic organization, service composition.
5. **Repositories:** Spring Data JPA, custom `@Query`, Specifications, projections, pagination.
6. **Security:** Spring Security config, `@PreAuthorize`, JWT/OAuth2, roles.
7. **Testing:** unit vs integration setup (JUnit 5, Mockito, `@SpringBootTest`, `@DataJpaTest`, Testcontainers), file naming and location.
8. **Migrations:** Flyway or Liquibase; file location and naming.
9. **Impact map:** packages/classes likely created or modified, one reason each.
