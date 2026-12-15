---
name: breaking-change-detector
description: >
  Detect and warn about breaking API, schema and interface changes before they are implemented, and propose a migration path.
  Use when removing or renaming endpoints, changing request/response formats or HTTP methods, dropping or retyping database columns,
  changing function signatures or auth schemes in a public interface, or reviewing a diff that touches routes, schemas or public contracts.
  Validates changes against the project's docs/project/api-strategy.md versioning rules.
  Also covers blast radius, the breakage grep does not show. Use when asked "what could this break" or when reviewing a small diff you do not trust.
metadata:
  scope: review
  version: "2.1.0"
  credits: "Blast radius reference adapted from pstack blast-radius by Lauren Tan, https://github.com/cursor/plugins/tree/main/pstack/skills/blast-radius"
---

# Breaking Change Detector

Safety gate that runs before an API, schema or public-interface change is implemented (and again when reviewing a diff). It classifies the change, measures who is affected, assigns a severity, checks the project's versioning policy and proposes a non-breaking path. Related: `api-designer` (designing new contracts), `refactoring-patterns` (behavior-preserving internal changes).

## Workflow

1. **Detect** the change type from the request or diff: endpoint removal/rename/method change, request or response shape change, column/table drop or retype, constraint change, function/method signature or return type change, auth scheme or permission change.
2. **Classify** (table below).
3. **Assess impact**: grep for usages (endpoint URL, column name, function name), check ORM models and queries, API logs or metrics if available, known clients (mobile, partners, other services). Decide whether the interface is public/published or private to one module (private changes with all call sites updated in the same change are not breaking).
4. **Assign severity** (table below).
5. **Load the versioning policy**: read `docs/project/api-strategy.md` if present and follow it (versioning style, deprecation period, supported-versions window, removal threshold). If missing, use the defaults: URL versioning, 6 months support, 90 days deprecation notice, backward compatibility required.
6. **Propose a migration path** from `references/migration-strategies.md` (deprecation headers, URL versioning, feature flags, redirects, additive/expand-contract schema migration, archive before delete, deprecate-and-replace for interfaces, notice templates, rollback).
7. **Block or warn** per severity, and offer to implement the migration path.

## Classification

| Class | Changes |
|-------|---------|
| Hard breaking | remove or rename endpoint, change URL or HTTP method, remove a required response field, add a required request field, drop a column, change auth scheme, remove a public method |
| Soft breaking (some clients) | change a response field type, error codes or default behavior, add a required query parameter with no default, tighten rate limits, change a return type to nullable |
| Non-breaking | add optional request field, add response field, add endpoint, deprecate without removing, make a required field optional |

Watch for the quiet ones: enum values added to a response that clients switch on, stricter validation, changed ordering/pagination defaults, changed timestamp or number formats, changed error body shape.

## Severity and action

| Severity | Examples | Action |
|----------|----------|--------|
| CRITICAL | remove or change a production endpoint in use without versioning; drop a column holding data; auth change that locks users out; break a partner integration under SLA | BLOCK until a migration plan is approved |
| HIGH | change required request fields or response format; change a public function signature; alter DB constraints; remove a rarely used endpoint | WARN, require justification and approval |
| MEDIUM | add a required parameter with a default; change optional field types; modify error messages; change internal interfaces | LOG and document in the change notes |
| LOW | add optional fields or endpoints, deprecate only, internal refactor | inform only |

Never ignore a CRITICAL finding; HIGH needs explicit approval.

## Detection heuristics

- **Endpoints**: deleted route/controller files; removed `router.*`/`@RequestMapping`/`@app.route` entries; before/after diff of request/response DTOs, `@Body`/validation schemas; HTTP method swaps; OpenAPI spec diffs (removed paths, newly required properties, narrowed types).
- **Database**: `DROP COLUMN`/`DROP TABLE`, `ALTER COLUMN ... TYPE`, `NOT NULL`/unique/foreign-key additions, renames; migration files with no matching expand step. Irreversible data loss is always CRITICAL: archive before delete.
- **Interfaces**: changed parameter lists, added required parameters, removed exports/methods, return type changes (for example `Promise<User>` to `Promise<User | null>` breaks every caller that dereferences the result). Count call sites and check whether the symbol is exported publicly.
- **Auth**: changed scheme, token claims or scopes, newly required permissions on an existing route.
- **Do not trigger** on purely additive changes, internal-only symbols with all call sites updated, or changes the user explicitly marks as safe.

## Output

```
BREAKING CHANGE DETECTED
Change: <what, where>            Severity: <CRITICAL|HIGH|MEDIUM>
Affected: <clients, call sites, data at risk, evidence (grep/log counts)>
Policy: <rule from api-strategy.md or default>
Safe path: <numbered steps, recommended option first>
Decision needed: <block / approve with justification / proceed>
```

Before approving removal: deprecate first (header + docs + notice), monitor usage until it reaches the policy threshold, then remove.

## Checklist

- CRITICAL: migration plan approved, data archived, rollback procedure written, clients notified, usage monitored.
- HIGH: justification recorded, deprecation timeline set, versioned or backward-compatible alternative offered.
- MEDIUM: change documented in the release notes or changelog.

## Beyond contracts: blast radius

For a change that is not a public contract (a shared helper, a library call, a cache, a wire format read by another service or language), grepping for callers is not enough. Find the one fact the change is safe because of and prove it by running real code, not by writing it up. Follow [references/blast-radius.md](references/blast-radius.md): how sure are you (a five-step ladder), where grep stops, honest risk lists and the report to hand back.

## Related Skills

- `build-the-lever` for the script that proves the one fact.
- `fan-out-patterns` for competing reviewers on a big or wide change.
- `refactoring-patterns` migration sweeps for internal APIs.
- `performance-measurement` when the risk is a performance regression.
