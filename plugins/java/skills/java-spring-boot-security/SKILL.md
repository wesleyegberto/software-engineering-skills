---
name: java-spring-boot-security
description: Use when adding or reviewing security in a Java Spring Boot service — authentication (OAuth2 resource server, JWT, sessions, MFA), authorization (@PreAuthorize, roles, ownership checks), input validation, CSRF, CORS, security headers, secrets, rate limiting, file uploads, PII in logs and dependency CVEs. Holds the rules and the release checklist, with a catalog of implementation code in references.
metadata:
  scope: implementation
  version: "2.0.0"
  related-skills: java-spring-boot-expert, java-spring-boot-testing, java-code-review, java-feature-development
---

# Spring Boot Security

Single source for security in Spring Boot 3.x and 4.x services: the rules, the review checklist and the implementation code. `java-spring-boot-expert` covers the rest of the stack and points here for anything security-related.

## References

Load only what the task needs.

| Topic | Reference | Load When |
|-------|-----------|-----------|
| Implementation code | `references/implementation.md` | Filter chain, OAuth2 resource server, self-issued JWT with refresh rotation, CORS bean, ownership checks in method security, WebFlux, security tests |
| MFA | `references/mfa.md` | Boot 4 / Security 7: `@EnableMultiFactorAuthentication`, one-time tokens, step-up authentication |

## Operating Rules

1. **Detect the baseline first**: Boot 3.x (Security 6) or 4.x (Security 7), MVC or WebFlux, and what already authenticates requests (identity provider, filter, session). Extend the project's mechanism instead of adding a second one.
2. **Prefer the framework to custom code.** An OAuth2 resource server beats a hand-written JWT filter; `PasswordEncoder` beats manual hashing; `@Valid` beats manual checks.
3. **Deny by default.** Every chain ends with `anyRequest().authenticated()` (or `denyAll()`); open paths one by one.
4. **Never trust the client**: identity comes from the authenticated principal, never from a request field (`userId` in the body or path is a claim to verify, not a fact).

## Authentication

- Prefer an OAuth2 resource server (`issuer-uri`, audience check) when an identity provider exists. Self-issued JWT is the fallback and has more ways to go wrong.
- Self-issued tokens: short-lived access token (5-15 min), single-use rotating refresh token stored server-side, a `token_use` claim so an access token cannot be used as a refresh token. Prefer asymmetric keys (JWKS) when other services validate the token; a symmetric secret needs at least 256 bits, from the environment or a vault.
- Browser sessions: `HttpOnly`, `Secure` and `SameSite` cookies.
- Logout for stateless JWT means revoking the refresh token. Clearing the `SecurityContext` does nothing.
- Return the same error for unknown user and wrong password, and the same response for an existing and a new email on registration (no user enumeration).
- Never log a token, a password or the `Authorization` header, including on validation failures.

Code: `references/implementation.md` → sections 2 to 4. MFA: `references/mfa.md`.

## Authorization

- Enable `@EnableMethodSecurity` and put the guard on the **service** method, so controllers, listeners and schedulers all go through it.
- Use `@PreAuthorize` and check ownership **before** the work. `@PostAuthorize` runs after the method, so a write has already happened when it fails; use it only on reads.
- The principal is a `String` or a `Jwt`, not your user entity: `authentication.principal.id` does not exist (on a `Jwt` it is the `jti`). Resolve ownership in a bean, `@authz.isSelf(#userId, authentication)`.
- Authorization decides who may call, not which rows they see. Filter lists in the query (`WHERE owner_id = :id`), not with `@PostFilter` on a full table load.
- Expose only the roles and scopes the endpoint needs; do not reuse an admin role for convenience.

Code: `references/implementation.md` → section 6.

## Input Validation

- `@Valid` on every `@RequestBody`, `@Validated` on path and query parameters, and a constraint on every DTO field.
- Bound everything an attacker can inflate: string length, collection size, page size, upload size.
- Sanitize HTML with an allow-list before storing or rendering it.
- Never bind request bodies to JPA entities (mass assignment); use request DTOs.
- Native queries use `:param` bindings; never concatenate user input into a query. `ORDER BY` columns come from an allow-list, since they cannot be bound.

## Passwords

- Hash with the `PasswordEncoder` bean, never plaintext, never your own hashing. `PasswordEncoderFactories.createDelegatingPasswordEncoder()` lets you change the algorithm later without a data migration.
- Enforce a minimum length and reject known breached passwords on new credentials.

## CSRF

- Browser sessions or forms (cookie-based auth): keep CSRF enabled and send the token in forms or headers.
- Stateless API authenticated only by a Bearer token, no session cookie: disable CSRF and keep `SessionCreationPolicy.STATELESS`.
- If an endpoint accepts both a cookie and a Bearer token, CSRF stays enabled.

## CORS

- Configure CORS once, in the security filter chain (`CorsConfigurationSource` bean), not per controller.
- Explicit origins per environment from configuration. Never `*` in production, and never a wildcard header list together with `allowCredentials(true)`.

Code: `references/implementation.md` → section 5.

## Security Headers

Spring Security sends the safe defaults (`X-Content-Type-Options`, `Cache-Control`, HSTS over HTTPS, `X-Frame-Options`); do not turn them off. Add a `Content-Security-Policy` (`default-src 'none'` is enough for a pure JSON API) and a `Referrer-Policy`. `X-XSS-Protection` is obsolete.

## Secrets

- No secrets in source, in `application.yml`, in images or in logs; only `${PLACEHOLDER}` values in the repository, resolved from the environment or a vault.
- Separate secrets per environment, and rotate tokens and database credentials on a schedule.
- Never expose `/actuator/env`, `/actuator/configprops` or `/actuator/heapdump` to untrusted callers.

## Rate Limiting

- Gateway-level limits, or Bucket4j on expensive endpoints. Always on login, registration, refresh and password reset.
- Return 429 with `Retry-After`; log and alert on bursts.
- Implementation, including the client-IP and proxy caveats: `java-spring-boot-expert` → `references/patterns.md` ("Rate Limiting").

## Errors

- Return a generic message and a stable error code; never a stack trace, SQL, class name or "user not found" detail. Map exceptions in one `@RestControllerAdvice` (`java-spring-boot-expert` → `references/web.md`).
- 401 means "who are you", 403 means "you may not". For resources the caller may not know exist, prefer 404 over 403.

## Logging and PII

- Never log secrets, tokens, passwords or full card numbers. Redact or mask personal data (document numbers, email, phone).
- Log security events: login success and failure, refresh reuse, access denied, role changes. Structured JSON, with a correlation id.

## File Uploads

- Validate size, extension and content type, and check the real content (magic bytes), not the client-supplied `Content-Type`.
- Generate the stored file name; never use the client name for the path (path traversal). Store outside the web root, scan if required.
- Set `spring.servlet.multipart.max-file-size` and `max-request-size`.

## Dependencies

Run OWASP Dependency-Check, Snyk or Dependabot in CI, fail the build on known CVEs above the agreed severity, and keep Spring Boot and Spring Security on supported versions.

## Testing

Cover for each protected endpoint: no credentials (401), wrong role (403), right role (200) and another user's resource (403 or 404). Code: `references/implementation.md` → section 8; test layers: `java-spring-boot-testing`.

## Checklist Before Release

- [ ] Auth tokens validated (signature, issuer, audience, expiry) and typed (access vs refresh)
- [ ] Refresh tokens single-use and revocable; logout revokes them
- [ ] Authorization enforced in the service layer, ownership checked before the work
- [ ] Chain ends with `anyRequest().authenticated()`; actuator exposure limited
- [ ] Inputs validated and bounded; request DTOs, not entities; no concatenated SQL
- [ ] CSRF posture correct for the app type; CORS origins explicit per environment
- [ ] Secrets externalized; none committed or logged
- [ ] Security headers configured; rate limiting on auth and expensive endpoints
- [ ] Error responses leak no internals or user existence
- [ ] Dependencies scanned and up to date
- [ ] Logs free of sensitive data; security events logged
- [ ] Security tests cover 401, 403 and cross-user access

**Remember**: deny by default, validate inputs, least privilege, and prefer the framework to custom code.
