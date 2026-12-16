# Prompt — Explorer

Launch with `$FEATURE` replaced. Paths and file names inside the prompt are kept as in the orchestrator.

```
Agent:
  subagent_type: "programming-skills:code-explorer"
  description: "Explore Node.js codebase for $FEATURE"
  prompt: |
    You are a codebase explorer. Analyze this Node.js project to map existing
    patterns and identify exactly what needs to change to implement this feature.

    ## Feature Requirements
    (Read `.node-dev/requirements.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## What to explore and document:

    1. **Project structure**: Folder and module organization — how routes, controllers,
       services, repositories/DAOs, models, middleware, and config are structured.
       Note whether it's organized by layer or by domain/feature.

    2. **Framework and runtime**: Which framework is in use (Express, Fastify, NestJS,
       Koa, etc.), Node.js version, and whether the project uses TypeScript or JavaScript.
       Note the tsconfig or Babel config if present.

    3. **ORM / Database layer**: Which ORM or query builder is used (Prisma, TypeORM,
       Sequelize, Mongoose, Drizzle, Knex, raw SQL, etc.), how models/schemas are
       defined, and where migrations or seed files live.

    4. **Routing patterns**: How routes are defined and registered, how route parameters,
       query strings, and request bodies are handled, how versioning is done.

    5. **Middleware patterns**: Authentication middleware (JWT, session, OAuth), validation
       middleware (Zod, Joi, express-validator, class-validator), error handling middleware,
       logging middleware.

    6. **Service layer patterns**: How business logic is organized, how dependencies are
       injected or composed (DI container, manual wiring, NestJS DI, etc.).

    7. **Error handling**: How errors are thrown (custom error classes vs. standard),
       how they're caught (global handler, try/catch patterns), response error shapes.

    8. **Testing patterns**: Test setup (Jest, Vitest, Mocha), how integration/API tests
       are structured (Supertest, test containers, in-memory DB), mocking patterns,
       test file naming and location conventions.

    9. **Impact map**: List the specific modules/files/directories that will likely be
       created or modified for this feature, with a brief reason for each.

    Write your findings as a structured markdown document with clear headings.
    Focus on what a developer needs to know to implement this feature consistently
    with the existing codebase.
```
