# Diagrams with Mermaid

## Choosing the type
| Need | Type |
|------|------|
| Process, decision tree, architecture sketch | `flowchart` (prefer over legacy `graph`) |
| API/service interaction over time | `sequenceDiagram` |
| Data model | `erDiagram` |
| Class/domain model | `classDiagram` |
| Lifecycle | `stateDiagram-v2` |
| User flow | `journey` |
| Schedule | `gantt`, `timeline` |
| Prioritization | `quadrantChart` |
| Branching history | `gitGraph` |

## Process
1. Pick the type that fits the data; one idea per diagram (split when over about 15 nodes).
2. Meaningful labels; consistent shapes and colors; direction `LR` for flows, `TB` for hierarchies.
3. Validate rendering (e.g. `npx -p @mermaid-js/mermaid-cli mmdc -i in.mmd -o out.svg`) before delivery.
4. Deliver a basic and a styled version, with `%%` comments on non-obvious syntax; add a one-line caption with what the diagram shows, and mention alternative diagram types and export options (SVG/PNG) when relevant.

## Syntax gotchas
- Quote labels with special characters: `A["Order (v2)"]`; parentheses, brackets, colons and `end` (lowercase) break unquoted labels.
- Node IDs cannot be reserved words (`end`, `graph`, `subgraph`); do not start an ID with `o` or `x` directly after `---` (parsed as an edge marker: add a space).
- Line breaks in labels: `<br/>`; avoid raw `;` and `#` (use `#59;` / `#35;` entities).
- sequenceDiagram: declare `participant X as Long Name`; use `activate`/`deactivate` or `+`/`-`; `alt/else/end`, `loop`, `par` blocks must be closed.
- erDiagram: cardinality `||--o{`; attribute lines are `type name PK|FK`; relationship labels are required and quoted if spaced.
- stateDiagram-v2: use `[*]` for start/end; composite states with `state X { ... }`.
- Styling: `classDef name fill:#f9f,stroke:#333;` then `class A,B name;`; themes via `%%{init: {'theme':'neutral'}}%%`.
- Comments use `%%` on their own line.
- GitHub/GitLab renderers lag behind latest Mermaid: avoid brand-new diagram types when the target is a README.
- Accessibility: add `accTitle:` and `accDescr:` and a text summary next to the diagram.
