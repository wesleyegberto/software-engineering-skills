# Worked example

A complete plan in miniature, one paragraph per step.

Feature: *email + password sign-in with refresh tokens* in a Next.js + Prisma app.

**Constraints (cites `docs/project/tech-stack.md`, `api-strategy.md`):** Next.js App Router, Prisma/PostgreSQL, REST under `/api/v1`, Problem Details errors.

**Reuse:** `lib/validators/email.ts:1-30` (use as is); `prisma/schema.prisma` model `User` (extend: `passwordHash`, `refreshTokenHash`); `lib/api/withAuth.ts:5-40` (copy the pattern for the JWT guard). Saves roughly the validation and model work.

**Architecture:** `AuthService` (signup, login, refresh, logout) in `lib/auth/`; route handlers `app/api/v1/auth/{signup,login,refresh,logout}/route.ts`; `useAuth` hook over the existing `apiClient`; pages `/auth/login`, `/auth/signup`. Use the `jsonwebtoken` library already in `package.json` instead of custom code.

**Data model:** extend `User` with `passwordHash` and `refreshTokenHash`. The new `passwordHash` is NOT NULL: it is a breaking change for existing rows, so add it nullable, backfill (existing users reset their password), then constrain in a later migration.

**Contract (signup):** `POST /api/v1/auth/signup` request `{ email, name, password (8-128, 1 upper, 1 lower, 1 digit) }`; `201 { user: {id,email,name,createdAt}, tokens: {accessToken (15 min), refreshToken (7 d)} }`; errors `400` validation, `409` email already registered. Login: `200` same shape, `401` invalid credentials.

**Testing:** integration tests per endpoint through the route handlers with a real test database (signup success/duplicate/weak password; login success/wrong password; refresh success/expired token); a parameterized test for the password policy; one E2E for sign-up then login. No unit tests for the validators already covered by the library, DTOs or form wiring.

**Estimate:** 2 components + 3 layers ≈ 22 tasks, +2 migration, +5 auth, -3 reuse = **26 tasks** (medium).
