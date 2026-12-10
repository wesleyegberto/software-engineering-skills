# Developer Docs, User Guides, ADRs and Technical Blogs

## Style by content type
- Technical blog: conversational but authoritative; open with a hook (problem, stakes, promise); include failures and lessons learned.
- Documentation: clear, direct, objective; consistent terminology.
- Tutorials: encouraging, step by step (see `tutorials.md`).
- Architecture docs: precise and systematic (see `architecture-docs.md`).

## Audience adaptation
Junior: more context and "why". Senior: implementation patterns, direct. Technical leaders: strategic implications, decisions, team impact. Non-technical: business value, outcomes, analogies.

## Templates
Blog post: Title (promises value) -> Hook/Stakes/Promise -> The Challenge -> The Approach -> Implementation deep dive (code, tradeoffs) -> Results and metrics -> Lessons learned -> Next steps.

Feature documentation: Overview (what, when to use, when NOT to use) -> Quick start -> Core concepts (mental model) -> API reference -> Examples -> Troubleshooting.

User guide: Overview (what is it, who is it for, time) -> Getting started (prerequisites, first steps with a verification) -> Common workflows (goal, steps with expected results, tips) -> Troubleshooting table (problem | solution) -> FAQs -> Resources. Task-oriented titles ("How to export data", not "Export feature").

ADR (Nygard format):
```markdown
# ADR-NNN: Short title
**Status**: Proposed | Accepted | Deprecated | Superseded by ADR-XXX
**Date**: YYYY-MM-DD   **Deciders**: names
## Context     (forces at play: technical, organizational, political)
## Decision    (the change we are making)
## Consequences (Positive / Negative / Neutral, tradeoffs accepted)
## Alternatives Considered (option, pros, why not chosen)
## References
```
ADR rules: one decision per ADR; immutable once accepted (new context = new ADR); include the data that informed it.

## Writing process
1. Plan: audience, learning objective or key message, outline.
2. Draft for completeness; mark unverified facts `[TODO]`.
3. Technical review: run code, check versions, security of example code, performance claims backed by data.
4. Edit: flow, shorter sentences, remove redundancy.
5. Polish: code fences with language, links, images/diagrams, proofread.

## Style rules
- Active voice, "you" when instructing; "we" for shared discovery; confident but humble.
- Always show command and expected output; include versions; consistent paths.
- Headers: Title Case levels 1-2, sentence case below. Bold for UI elements, italics for first use of a term.
- Pitfalls: implementation before the problem, assumed knowledge, missing "so what", too many options instead of a recommendation, untested or insecure examples, jargon without definition, walls of text.

## Quality checklist
Clarity (a junior can follow), accuracy (examples run), completeness (promised topics covered), usefulness, scannability, accessibility for non-native readers, sources cited.

## Series and DX docs
Keep a consistent voice across a blog series, link previous posts, build complexity progressively. Onboarding guides minimize time-to-first-success; migration guides cover edge cases; error messages suggest fixes.
