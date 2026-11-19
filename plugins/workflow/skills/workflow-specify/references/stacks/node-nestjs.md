# Node.js / NestJS exploration checklist

Exploration checklist for `/workflow-specify` (Step 1) and `/workflow-plan` (Step 1, gaps only). For each point, record in `codebase-analysis.md` what the project does today, in one or two lines with an example location. Skip points that do not apply to the feature.

1. **Structure:** modules/feature folders; where controllers, services, providers, DTOs, entities and config live.
2. **API layer:** routing/controllers, DTO validation (class-validator, zod, joi), error handling (filters, middleware).
3. **Services and DI:** provider composition, transactions, async patterns, background jobs.
4. **Persistence:** ORM/query layer (TypeORM, Prisma, Mongoose, Knex), repositories, migrations.
5. **Security:** guards, auth strategy (JWT/OAuth2), roles/permissions.
6. **Testing:** runner (Jest/Vitest), unit vs e2e setup, mocking conventions, file naming.
7. **Config and integration:** env/config handling, HTTP clients, queues/events.
8. **Impact map.**
