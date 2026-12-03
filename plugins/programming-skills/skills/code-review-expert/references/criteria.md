# Review Criteria (criteria-only use)

For callers that own the workflow and the output (e.g. `workflow:workflow-verify`): apply these
criteria to the diff the caller gives. Skip this skill's preflight, output format and "Next Steps"
questions; report in the caller's format. Report only real defects with `file:line`, how they show
up and a specific fix; no style-only findings, no praise.

Severity: P0 → critical (security hole, data loss, correctness bug), P1 → high (logic error,
broken contract, performance regression), P2 → medium (limited effect, edge case), P3 → low.

## Correctness and boundaries

- Logic that does not do what its caller or the spec expects; broken existing behavior.
- Null/undefined access, empty collections, `arr[0]` without a length check, truthy checks that
  reject valid `0`/`""`/`false`, division by zero, off-by-one in loops, slices and pagination.
- Missing transactions or partial writes, weak validation before persistence, non-idempotent
  retryable operations.

## Error handling

- Swallowed exceptions (empty catch, log-and-forget), overly broad catch, unhandled async errors.
- Internal details or stack traces leaked to users; failures the caller cannot detect.

## Security

- Injection (SQL/NoSQL/command/GraphQL) by string building; XSS (unescaped output, `innerHTML`);
  SSRF on user-controlled URLs; path traversal; prototype pollution.
- New entry points without authentication/authorization; missing ownership or tenant checks
  (IDOR); trusting client-provided roles, flags or ids.
- Tokens: accepted `none`/wrong algorithm, missing `exp`/`iss`/`aud` validation, sensitive data in
  the payload.
- Secrets or credentials in code, config or logs; PII in logs or error messages.
- Permissive CORS with credentials; weak crypto (MD5/SHA1 for security, hardcoded IV/salt, ECB).
- New dependencies unpinned, from untrusted sources or with known CVEs.

## Concurrency

- Shared state mutated without synchronization; lazy init without locking.
- Check-then-act (TOCTOU): exists→create, balance check→debit, authorized→perform.
- Read-modify-write without a transaction, an atomic update or optimistic/pessimistic locking;
  concurrent inserts racing a unique constraint; cache invalidation and event ordering races.

## Performance and resources

- N+1 queries, unbounded result sets (no pagination), `SELECT *` on wide tables, queries on
  unindexed columns the change introduced.
- Expensive work in hot paths or loops; blocking I/O in async code; missing timeouts or retries
  on external calls; unbounded loops, recursion, collections or in-memory file loads; ReDoS.
- Caches without TTL or invalidation, or caching user-specific data globally.

## Design (only when it causes a real defect or blocks the change's evolution)

- A module with unrelated responsibilities, high-level logic tied to a concrete implementation,
  subclasses that break their base contract, dead or duplicated code the change introduced.
