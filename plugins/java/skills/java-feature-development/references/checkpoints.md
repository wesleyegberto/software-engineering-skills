# Checkpoint prompts

## PHASE CHECKPOINT 1 — Architecture Review

```
Architecture design complete. Review .java-dev/architecture.md for full details.

Baseline: [Boot/Java versions, stack]
Components: [controller/service/repository names]
Data model: [new entities/tables and migrations]
API: [new endpoints]
Security: [auth requirements summary]

1. Approve — proceed to implementation
2. Request changes — tell me what to adjust
3. Pause — save progress and stop here
```

## PHASE CHECKPOINT 2 — Implementation Review

```
Implementation complete. Review .java-dev/implementation.md for full details.

Files created: [count] | Files modified: [count]
Key changes: [2-3 bullets]
Migrations: [list, or "None"]
Build/test run by the engineer: [command and result]

1. Approve — proceed to testing, verification and code review
2. Request changes — tell me what to fix
3. Pause — save progress and stop here
```

## PHASE CHECKPOINT 3 — Quality Review

```
Testing, verification and review complete. Review .java-dev/quality.md for full details.

Build: [PASS/FAIL] | Static analysis: [PASS/FAIL]
Tests: [passed]/[total] | Coverage (new code): [%]
Security scan: [N CVE findings]
Code review: [Critical] Critical | [High] High | [Medium] Medium
Overall assessment: [Approved / Approved with minor fixes / Requires changes]
Fix rounds used: [0-2]  Unresolved items: [list, or "None"]

1. Approve — proceed to final delivery
2. Request changes — tell me what to fix
3. Pause — save progress and stop here
```
