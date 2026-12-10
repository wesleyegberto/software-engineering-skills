---
name: nodejs-backend-patterns
description: Decision guide and pattern catalogue for production Node.js backend services (Express, Fastify) — layering, dependency injection, middleware order, error handling, database pooling and transactions, caching, API response format, graceful shutdown. Use when creating or reviewing Node.js servers, REST APIs or microservices, structuring a service, writing middleware, or choosing between Express and Fastify.
metadata:
  scope: implementation
  version: "2.0.0"
---

# Node.js Backend Patterns

Always follow the conventions already present in the project (framework, folder layout, validation library, logger) over what is written here. This skill adds decision rules and gotchas; the reference files hold copy-ready code.

## Pick the framework (new services only)

| Situation | Choose |
|---|---|
| Existing Express codebase, large middleware ecosystem needed | Express (v5 forwards rejected promises from async handlers to the error middleware; on v4 wrap handlers or use `express-async-errors`) |
| New service, JSON-heavy, schema-first validation, throughput matters | Fastify (schemas give validation + serialization, plugin encapsulation) |
| Large team, DI and module boundaries wanted out of the box | NestJS (see `frontend:nestjs-expert`) |

## Structure

- Layers: `routes/controller` (HTTP only: parse, validate, call, map to status) -> `service` (business rules, no `req`/`res`) -> `repository` (queries only). Dependencies point inward.
- Wire dependencies by constructor injection in one composition root (`container.ts` or `app.ts`). A DI container is only worth it when the graph is large; otherwise plain factories are enough and trivially testable.
- Separate `app` (builds and exports the server) from `server` (calls `listen`) so integration tests can import `app` without opening a port.
- Code: `references/layered-architecture.md`.

## Middleware rules

Order matters; register in this order: request id / logging -> security headers (`helmet`) and CORS -> body parser with a size limit -> rate limiting -> authentication -> validation -> routes -> 404 -> error handler (last).

- Validate every external input (body, query, params, headers) with a schema library (Zod, Joi, Fastify JSON schema) at the edge; services receive typed, trusted data.
- Rate-limit by IP and, after auth, by user/key; use a shared store (Redis) as soon as more than one instance runs. Stricter limits on login and password reset.
- CORS: explicit origin allow-list in production, never `*` with credentials.
- Log structured JSON (Pino) with a request id; never log tokens, passwords or full bodies.
- Code: `references/middleware.md`.

## Error handling

- Throw typed errors (`AppError` with `statusCode`, `code`, `isOperational`); services never touch the HTTP response.
- One global error handler maps operational errors to the response envelope and logs unexpected ones with the stack; unexpected errors return a generic 500 (no internal message to the client).
- Register `process.on('unhandledRejection')` / `uncaughtException` handlers that log and exit; let the supervisor restart. Do not try to continue.
- Use a single response envelope for the whole API (success and error) and keep it consistent.
- Code: `references/error-handling.md`.

## Database and cache

- One pool per process, sized against the DB `max_connections` divided by instance count; always release the client in `finally`.
- Transactions: check out one client, `BEGIN` ... `COMMIT`, `ROLLBACK` in `catch`, release in `finally`. Never run transactional queries through the pool object.
- Parameterised queries only; no string-built SQL.
- Cache-aside with TTL and explicit invalidation on writes; namespace keys; treat cache failure as a miss, not an error. Do not cache per-user data under a shared key.
- Code: `references/database-and-caching.md`.

## Auth

Not repeated here: use `node:auth-implementation-patterns` (JWT, sessions, OAuth2, RBAC, password hashing).

## Production checklist

- Config from environment, validated at startup (fail fast on missing variables); no secrets in the repo.
- Health endpoints: liveness (process up) separate from readiness (DB/cache reachable).
- Graceful shutdown: on `SIGTERM` stop accepting connections (`server.close`), drain in-flight requests, close DB/Redis pools, then exit; set a hard timeout.
- Timeouts on every outbound call (`AbortSignal.timeout`), retries only for idempotent operations, with backoff.
- Never block the event loop: no sync fs/crypto in request paths; CPU-heavy work goes to worker threads or a job queue.
- Compression and TLS usually belong to the reverse proxy; do not duplicate them in the app without a reason.

## Tests

Load `node:javascript-testing-patterns` (Supertest integration tests against the exported `app`).
