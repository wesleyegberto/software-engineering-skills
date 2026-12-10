---
name: auth-implementation-patterns
description: Decision guide for authentication and authorization in Node.js APIs — choosing between JWT, server sessions and OAuth2/OIDC, refresh-token rotation, cookie flags, password hashing, RBAC vs permissions vs ownership checks, brute-force protection. Use when implementing login, tokens, sessions, social login or access control, securing an API, or reviewing/debugging auth and security issues.
metadata:
  scope: implementation
  version: "2.0.0"
---

# Authentication & Authorization

Prefer a vetted library or the identity provider already used by the project (Passport, `jose`, Auth0/Keycloak/Cognito, framework auth) over hand-rolled crypto. Code samples live in `references/`; this file is the decision guide.

## Choose the mechanism

| Situation | Use |
|---|---|
| Browser app on the same site as the API | Server session in an `httpOnly; Secure; SameSite=Lax` cookie (+ CSRF protection for state-changing routes). Simplest and revocable |
| Mobile app, third-party API consumers, service-to-service | Short-lived JWT access token + rotating refresh token |
| Login with Google/GitHub/corporate IdP | OAuth2 Authorization Code + PKCE (OIDC for identity); never the implicit flow |
| Multiple services trusting one issuer | Asymmetric JWT (RS256/ES256), verify via JWKS; keep signing keys only on the issuer |
| Need instant revocation | Sessions, or JWT with a denylist / short TTL + refresh revocation |

Code: `references/jwt.md`, `references/sessions-and-oauth.md`.

## JWT rules that are easy to get wrong

- Access token 5-15 min; refresh token days, stored hashed server-side, **rotated on every use**; reuse of an old refresh token revokes the whole family.
- Pin the algorithm on verify (`algorithms: ['HS256']` or RS256); reject `alg: none`; validate `iss`, `aud`, `exp`.
- Never keep tokens in `localStorage` (XSS); use `httpOnly` cookies, or memory for access tokens plus a cookie for refresh.
- Secrets/keys come from the environment/secret manager, differ per environment and can be rotated (`kid`).
- Do not put PII or mutable permissions in the payload; payload is readable by anyone.
- Return the same error for "unknown user" and "wrong password"; keep timing similar.

## Passwords

- argon2id (or bcrypt cost >= 12) with per-hash salt; never SHA/MD5, never reversible encryption.
- Enforce length (>= 12) and check against breached lists rather than composition rules; do not truncate.
- Reset flow: single-use random token, stored hashed, expires in <= 1 h, invalidates existing sessions on success; response identical whether the email exists or not.
- Code: `references/password-and-rate-limiting.md`.

## Authorization

| Need | Model |
|---|---|
| Few fixed roles | RBAC (`requireRole('admin')`) |
| Fine-grained, changes without deploy | Permission-based (`user.can('orders:refund')`), roles map to permission sets |
| "Only the owner may edit" | Ownership check **in the service/query** (`WHERE id = ? AND owner_id = ?`), not only in the route |
| Multi-tenant | Tenant id from the token/session, injected into every query; never from the request body |

- Authorize on the server for every request; UI hiding is not access control.
- Deny by default; return 404 instead of 403 when revealing existence is itself a leak (IDOR).
- Code: `references/authorization.md`.

## Hardening checklist

- Rate-limit login, refresh, reset and registration (per IP and per account); lock out or add a delay after repeated failures. Shared store (Redis) when multi-instance.
- Cookies: `httpOnly`, `Secure`, `SameSite`, explicit `maxAge`; regenerate the session id on login; destroy on logout.
- CSRF protection for cookie-authenticated mutations (SameSite + token or custom header).
- Log security events (login failure, token reuse, permission denied) without secrets; alert on spikes.
- MFA for privileged accounts; HTTPS everywhere; `helmet` headers.
- Test the negative paths: expired token, tampered token, wrong audience, other tenant's resource, missing role.

For a broader vulnerability review use `programming-skills:code-review-security`.
