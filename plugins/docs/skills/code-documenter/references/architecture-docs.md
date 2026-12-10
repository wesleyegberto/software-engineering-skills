# Architecture Documentation (long-form, from an existing codebase)

Captures the what AND the why of a system. Use for system manuals, architecture guides, technical deep-dives, onboarding handbooks. For C4 diagrams use the `architecture` plugin skills; for ADRs see `developer-docs-and-blogs.md`.

## Process
1. Discovery: analyze structure and dependencies, key components, patterns, data flows, integration points. Read the code; do not guess.
2. Structuring: chapter hierarchy with progressive disclosure, planned diagrams (see `diagrams-mermaid.md`), a glossary for consistent terminology.
3. Writing: executive summary first, then high level to implementation detail; explain the rationale of each design decision; use concrete examples from the codebase.

## Section checklist
1. Executive summary (one page, for stakeholders)
2. Architecture overview (boundaries, components, interactions)
3. Design decisions and rationale
4. Core components (per module/service)
5. Data models and data flow
6. Integration points (APIs, events, external dependencies)
7. Deployment architecture and operations
8. Performance characteristics (bottlenecks, benchmarks with methodology)
9. Security model (authn, authz, data protection)
10. Appendices (glossary, references, detailed specs)

## Rules
- Document the current state and, where it explains the design, the evolutionary history.
- Include troubleshooting and common pitfalls.
- Give reading paths per audience (developers, architects, operations).
- Link to code as `path/to/file:line`; use tables for structured data and blockquotes for notes.
- Mark facts you could not verify in the code as open questions instead of asserting them.
