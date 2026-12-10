# API Documentation (spec, portal, SDKs)

Complements `interactive-api-docs.md` (tooling samples) and the framework references. Use this for the workflow and quality bar.

## Workflow
1. Identify the consumers (internal team, partners, public) and their time-to-first-success goal.
2. Prefer generating the spec from code annotations (see the framework reference); hand-write OpenAPI 3.1 only when API-first.
3. Document per endpoint: purpose, auth scheme, request and response examples (success AND each error), rate limits, idempotency, pagination.
4. Validate: `npx @redocly/cli lint openapi.yaml`; run every curl/code sample against a mock or sandbox.
5. Plan lifecycle docs: changelog, deprecation timeline, migration guide for breaking changes (v1 -> v2).

## Non-obvious rules
- OpenAPI 3.1 uses JSON Schema 2020-12: `type: [string, "null"]` instead of `nullable: true`; do not mix 3.0 and 3.1 idioms.
- Use AsyncAPI for event/WebSocket/webhook-based APIs; document webhook payloads, retries, and signature verification with a working verification snippet.
- Every security scheme needs a working example (how to obtain the token, not only the header name). Document OAuth2 flows step by step.
- Examples must be realistic and consistent across endpoints (same IDs/entities); never leave `string` placeholders.
- Errors: one shared error schema, one table of codes with cause and fix.
- Developer portal: one entry point per persona, search, a "first call in 5 minutes" quickstart, versioned docs, feedback link.
- SDK generation: pin the generator version, generate in CI, version the SDK independently, and document install and auth per language.

## Output
OpenAPI/AsyncAPI file(s), portal or site config, quickstart, error reference, changelog/migration notes.
