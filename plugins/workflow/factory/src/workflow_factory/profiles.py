"""Profile of each stack: who does what, the structure it delivers and what it must do well.

Captured from the `*-feature-development` skills (implementation, testing, verification and
review phases), which are the interactive reference. Only what the factory uses in the
`implementer: internal` mode lives here: the process belongs to the factory, the knowledge stays
in each plugin's skills, loaded on demand by the agent.

`tests/test_factory.py` checks that every agent and skill named here exists in the plugins.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Team:
    """Subagent of each role in the stack (`plugin:agent`), as the skills map them.

    In the factory, explorer and designer match the `prd`/`plan` stages; developer and tester
    run in the implementer session (which may delegate to them); reviewer is the review agent.
    """

    explorer: str
    designer: str  # architect (backend) or UX (frontend)
    developer: str
    tester: str
    reviewer: str


@dataclass(frozen=True)
class Gate:
    """Check the implementer runs before the handoff."""

    name: str
    how: str


@dataclass(frozen=True)
class StackProfile:
    key: str
    persona: str  # who the implementer is
    structure: str  # what a unit of this stack usually delivers
    team: Team
    instructions: tuple[str, ...]  # what the developer must do well
    skills: tuple[tuple[str, str], ...]  # (skill, when to use it) for implementing
    test_rules: str  # key of TEST_RULES
    test_skills: tuple[tuple[str, str], ...]
    gates: tuple[Gate, ...]
    review_focus: tuple[str, ...]  # what the reviewer checks beyond the general criteria
    review_skills: tuple[tuple[str, str], ...] = field(default=())
    security: bool = False  # applies the per-endpoint security checklist


_EXPLORER = "programming-skills:code-explorer"
_TESTER = "programming-skills:test-automator"
_REVIEWER = "programming-skills:code-reviewer"

SECURITY_CHECKLIST = (
    "Security checklist for every new endpoint or handler: authentication enforced on the "
    "server; authorization checks that the caller owns the resource or has the role, before "
    "read, update and delete (no IDOR); schema validation on the server (never trust the "
    "client); responses built from an explicit schema (no password, token or internal "
    "fields); rate limiting on authentication and expensive endpoints; security events "
    "(authentication failures, permission denials, sensitive changes) logged without secrets."
)

_TEST_COMMON = """Goal: the SMALLEST test suite that would catch a real regression in this unit. Fewer,
higher-value tests beat exhaustive ones. Coverage is not a goal.

Before writing: list the existing tests, fixtures, helpers and test infrastructure and REUSE
them; extend the test files that already cover the touched code instead of adding new ones."""

_TEST_BUDGET = """Budget: a trivial unit gets a handful of tests. One test file per production unit; no
*-failure or *-edge-cases sibling files. Before finishing, name the real bug each test would
catch; delete the ones you cannot justify and the ones that repeat another test's scenario."""

TEST_RULES = {
    "backend": f"""{_TEST_COMMON}

Classify each new or changed production unit and write only the matching test type:
- Pure logic (calculators, policies, validators, state machines): plain unit test, one per
  business rule or boundary. Parameterized tests: at most 8 rows, each a different rule or
  boundary, never an enumeration of inputs.
- Orchestration (services, handlers, workers): ONE integration test per flow against the real
  stack (real internal modules, real or containerized test database). Fake only the process
  boundary (external HTTP, broker, clock). Do not mock repositories or internal services, and
  do not assert call counts on them.
- Simple CRUD without business logic: end-to-end integration tests only (real HTTP, service
  and database): the main flow, one 404, one 401/403 if secured, one 400 for schema
  validation (not one per field).
- Endpoints: one test per distinct behavior (success, the main validation error,
  authorization when secured, not-found when it applies), not one per field.
- Persistence: only custom queries and constraints, on the real database.

Do not test: getters and setters, DTOs, schemas and models without logic, plain field
mapping, serialization round trips, configuration and wiring, private functions, framework
behavior, test doubles.

{_TEST_BUDGET}""",
    "frontend": f"""{_TEST_COMMON}

Write only the matching test type:
- Logic (custom hooks with logic, reducers, utilities, validators): plain unit test, one per
  business rule or boundary. Parameterized tests: at most 8 rows.
- Components: through what the user sees and does. One test per distinct behavior (the main
  interaction; loading, error and empty states only when the component implements them with
  logic). Query by role or label, not by test id or class. Mock only the network boundary
  (MSW, or the fetch/API client); never mock child components or internal hooks.
- Flows: one integration test per user flow of the unit, rendering the real component tree
  with only the network boundary faked.
- End-to-end: at most ONE test for the primary happy path, and only if the project already
  has an end-to-end framework; do not repeat what the integration test covers.

Do not test: styling and class names, markup snapshots, prop pass-through, trivial wrappers
and presentational components without behavior, constants, types, framework behavior.

{_TEST_BUDGET}""",
}

_NODE_GATES = (
    Gate("build", "the project's `build` script, or `npx tsc --noEmit` for TypeScript"),
    Gate("lint", "the project's `lint` script, if configured"),
    Gate("tests", "the project's test script; record passed, failed and total"),
    Gate("security", "`npm audit --omit=dev`; record findings, do not upgrade anything"),
)

_FRONTEND_INSTRUCTIONS = (
    "Follow the component hierarchy and the user flows described in the plan and the spec.",
    "Implement every state the unit needs: loading, empty, error, success, and optimistic "
    "updates when they apply.",
    "Accessibility: semantic HTML, ARIA labels where needed, keyboard navigation.",
    "Keep components focused and composable; avoid monolithic components.",
)

_FRONTEND_REVIEW = (
    "every required state is implemented (loading, empty, error, success)",
    "accessibility: semantic HTML, labels, keyboard navigation",
    "no unnecessary re-renders or effects; state lives where it is used",
    "sensitive data is not exposed to the client; user input is not rendered as HTML",
)

PROFILES = {
    "java": StackProfile(
        key="java",
        persona="a senior Spring Boot engineer",
        structure="controller, service, repository, entities, DTOs and database migrations",
        team=Team(_EXPLORER, "java:java-architect", "java:java-spring-boot", _TESTER, _REVIEWER),
        instructions=(
            "Match the existing package naming, class structure, annotation usage, DTO "
            "conventions and error handling style.",
            "Constructor injection with `private final` fields for every dependency.",
            "Bean Validation annotations on every request DTO.",
            "`@Transactional` on service methods where the plan's decisions call for it.",
            "Migrations follow the project's Flyway or Liquibase conventions.",
            "Compile and run the tests of the code you touched before reporting; never report "
            "success on code that was not built.",
        ),
        skills=(
            ("java:java-spring-boot-expert", "Spring Boot references for the project's baseline (3.x or 4.x)"),
            ("java:java-tools", "look up symbols and sources, build and test with Maven"),
            ("java:java-jackknife", "inspect classes of the dependencies"),
            ("java:java-coding-standards", "code style and naming"),
            ("java:java-spring-boot-security", "when the unit involves authentication or authorization"),
        ),
        test_rules="backend",
        test_skills=(
            ("java:java-spring-boot-testing", "mandatory before writing tests: test strategy, "
             "base classes, Testcontainers"),
        ),
        gates=(
            Gate("verification", "follow the `java:java-spring-boot-verification-loop` skill: "
                 "build, static analysis, tests with coverage and security scan; use "
                 "`java:java-tools` for the Maven commands"),
        ),
        review_focus=(
            "layering: no persistence or business logic in controllers",
            "transactions: boundaries on the service, no lazy loading outside them, no N+1",
            "validation on request DTOs; entities are not exposed in the API",
            "migrations are backward compatible and match the entities",
        ),
        review_skills=(("java:java-code-review", "criteria, severity levels and report format"),),
        security=True,
    ),
    "python": StackProfile(
        key="python",
        persona="a senior Python backend engineer",
        structure="router or view, service, repository, model, schema and dependencies",
        team=Team(_EXPLORER, "programming-skills:principal-software-engineer",
                  "python:python-developer", _TESTER, _REVIEWER),
        instructions=(
            "Match the existing package layout, naming, sync or async style, error handling "
            "and dependency injection style.",
            "Type hints everywhere. In an async-first project use async/await consistently "
            "and never call blocking code inside an async request handler.",
            "Validate all incoming request data with the validation library the project "
            "already uses (Pydantic, DRF serializers, marshmallow).",
            "Raise typed exceptions and let the global handler deal with them, unless the "
            "project does it differently.",
            "Migrations follow the project's tooling and naming (Alembic, Django).",
        ),
        skills=(
            ("python:python-design-patterns", "idiomatic structure and design patterns"),
            ("python:python-type-safety", "type hints and static typing decisions"),
            ("python:python-async-patterns", "async/await, concurrency and background tasks"),
            ("python:python-error-handling", "exception hierarchies and error responses"),
            ("python:python-project-structure", "package and module layout"),
            ("python:django-expert", "when the project uses Django"),
        ),
        test_rules="backend",
        test_skills=(
            ("python:python-testing-patterns", "pytest patterns, fixtures and mocking"),
            ("python:temporal-python-testing", "when the unit involves Temporal workflows"),
        ),
        gates=(
            Gate("lint", "`ruff check` (and `ruff format --check`) if configured"),
            Gate("types", "`mypy` or `pyright` if configured"),
            Gate("tests", "the project's test command; record passed, failed and total"),
            Gate("security", "`pip-audit` and/or `bandit` if available; record findings, do "
                 "not upgrade anything"),
        ),
        review_focus=(
            "blocking calls inside async functions; missing `await`",
            "missing type hints, mutable default arguments, broad `except` clauses, unclosed "
            "resources (files, connections, sessions)",
            "layering: no database query in a view or router",
            "N+1 queries from ORM lazy loading, missing pagination",
        ),
        review_skills=(
            ("python:python-code-review", "criteria, severity levels and report format"),
            ("python:python-anti-patterns", "common Python pitfalls"),
            ("python:python-error-handling", "exception design"),
            ("python:python-performance-optimization", "performance checks"),
        ),
        security=True,
    ),
    "node": StackProfile(
        key="node",
        persona="a senior Node.js backend engineer",
        structure="router or controller, service, repository, model or schema, DTOs, "
                  "middleware and migrations",
        team=Team(_EXPLORER, "programming-skills:principal-software-engineer",
                  "node:typescript-developer", _TESTER, _REVIEWER),
        instructions=(
            "Match the existing folder structure, naming, module style (CommonJS or ESM), "
            "error handling, middleware composition and async patterns.",
            "async/await consistently; do not mix promises and callbacks.",
            "Validate all incoming request data with the validation library the project "
            "already uses (Zod, Joi, class-validator).",
            "Throw typed errors and let the global error handler deal with them, unless the "
            "project does it differently.",
            "Migrations and schema updates follow the project's tooling and naming.",
        ),
        skills=(
            ("node:nodejs-backend-patterns", "service architecture, middleware and error handling"),
            ("node:typescript-advanced-types", "type design, in TypeScript projects"),
            ("node:javascript-modern-patterns", "modern async and ES module patterns"),
            ("node:javascript-coding-standards", "code style and naming"),
            ("node:auth-implementation-patterns", "when the unit involves authentication or authorization"),
        ),
        test_rules="backend",
        test_skills=(
            ("node:javascript-testing-patterns", "Jest or Vitest patterns, mocking and fixtures"),
            ("node:node-tests", "Node.js test setup and Supertest patterns"),
        ),
        gates=_NODE_GATES,
        review_focus=(
            "unhandled promise rejections, missing `await`, blocking the event loop",
            "layering: no database access in a controller or router",
            "typed errors reach the global handler; no swallowed errors",
            "N+1 queries, missing pagination",
        ),
        security=True,
    ),
    "react": StackProfile(
        key="react",
        persona="a senior React engineer",
        structure="components, hooks, services (API client) and routing",
        team=Team(_EXPLORER, "frontend:ui-ux-designer", "frontend:react-developer", _TESTER, _REVIEWER),
        instructions=(
            "Match the existing naming, file structure, state management approach, API "
            "integration style and styling method.",
            *_FRONTEND_INSTRUCTIONS,
        ),
        skills=(
            ("frontend:react-expert", "React patterns and hooks"),
            ("frontend:react-patterns", "reusable component patterns"),
            ("frontend:react-state-management", "state management decisions"),
        ),
        test_rules="frontend",
        test_skills=(("frontend:e2e-testing-patterns", "end-to-end test guidance"),),
        gates=(
            Gate("types", "`npx tsc --noEmit`, in TypeScript projects"),
            *_NODE_GATES[1:2],
            Gate("build", "the project's `build` script"),
            *_NODE_GATES[2:],
        ),
        review_focus=_FRONTEND_REVIEW,
    ),
    "nextjs": StackProfile(
        key="nextjs",
        persona="a senior Next.js engineer",
        structure="routes, layouts, Server and Client Components and Server Actions",
        team=Team(_EXPLORER, "frontend:ui-ux-designer", "frontend:nextjs-developer", _TESTER, _REVIEWER),
        instructions=(
            "Match the existing naming, file structure, Server/Client Component boundaries, "
            "data fetching style and styling method.",
            "Default to Server Components; add `\"use client\"` only where interactivity needs it.",
            "Use Server Actions for mutations where appropriate, with validation and "
            "revalidation (`revalidatePath` / `revalidateTag`).",
            "Loading uses `loading.tsx` or `<Suspense>`; errors use `error.tsx`.",
            *_FRONTEND_INSTRUCTIONS,
        ),
        skills=(
            ("frontend:nextjs-expert", "App Router, Cache Components"),
            ("frontend:nextjs-app-router-patterns", "routing, layouts and data fetching"),
            ("frontend:react-expert", "React patterns and hooks"),
            ("frontend:react-patterns", "reusable component patterns"),
        ),
        test_rules="frontend",
        test_skills=(("frontend:e2e-testing-patterns", "end-to-end test guidance"),),
        gates=(
            Gate("types", "`npx tsc --noEmit`"),
            Gate("lint", "the project's `lint` script (`next lint` or ESLint), if configured"),
            Gate("build", "the project's `build` script (`next build`); it catches "
                 "Server/Client Component boundary errors"),
            *_NODE_GATES[2:],
        ),
        review_focus=(
            "Server/Client Component boundaries: no server-only code or secrets in client "
            "components; `\"use client\"` only where needed",
            "Server Actions validate their input and check authorization",
            "caching and revalidation are correct after mutations",
            *_FRONTEND_REVIEW,
        ),
    ),
}

# No stack detected: implement following the project's patterns, with the backend rules.
GENERIC = StackProfile(
    key="generic",
    persona="a senior software engineer",
    structure="whatever the unit's tasks list, following the project's own layout",
    team=Team(_EXPLORER, "programming-skills:principal-software-engineer",
              "programming-skills:software-engineer", _TESTER, _REVIEWER),
    instructions=("Match the existing structure, naming and error handling of the project.",),
    skills=(),
    test_rules="backend",
    test_skills=(),
    gates=(Gate("tests", "the project's test command; record passed, failed and total"),),
    review_focus=(),
)


def profile(stack: str | None) -> StackProfile:
    return PROFILES.get(stack or "", GENERIC)
