---
name: c4-model
description: Generate C4 architecture documentation at any level using one subagent per level (Code, Component, Container, Context). Use this skill whenever the user wants to document system architecture with the C4 model, create architecture diagrams, document code structure, define component boundaries, map deployment containers, or create system context diagrams. Trigger for prompts like "document architecture", "create C4 diagram", "generate architecture docs", "map system components", "create context diagram", "document this codebase architecture", or "analyze code structure with C4". Also use for the quick path of generating C4 diagrams from a project analysis into one markdown file with Mermaid C1-C4 diagrams. Always use this skill for C4 documentation requests, even partial ones like a single level.
metadata:
  author: Wesley Egberto
  version: "1.0.0"
  domain: api-architecture
  triggers: C4 model, architecture diagram, context diagram, container diagram, component diagram
  role: architect
  scope: design
  output-format: document
---

# C4 Model Documentation Orchestrator

Orchestrates four specialized agents to generate C4 model architecture documentation. Each agent targets one hierarchical level, producing documentation files that feed into the next level.

## C4 Levels Overview

| Level | Agent instructions | Input | Output files |
|-------|---------------------|-------|--------------|
| **Code** | `references/c4-code.md` | Source directories | `c4-code-<name>.md` per directory |
| **Component** | `references/c4-component.md` | `c4-code-*.md` files | `c4-component-<name>.md` + index |
| **Container** | `references/c4-container.md` | Component docs + deployment configs | `c4-container.md` + OpenAPI specs |
| **Context** | `references/c4-context.md` | Container/component docs + README/tests | `c4-context.md` |

## Quick path: single-file C4 from project analysis

Use when the user wants fast diagrams of a project rather than the full documentation set:

1. Analyze the project structure: modules, packages/folders and their responsibilities.
2. Detect external integrations (APIs, queues, files, databases) and relevant libraries/frameworks.
3. Generate Mermaid diagrams for C1 Context (`C4Context`), C2 Container (`C4Container`), C3 Component (`C4Component`) and C4 Code/dynamic view (`C4Dynamic`, or a class diagram per `references/c4-code.md`), using the real project structure and adapting detail to its size.
4. If any point is ambiguous, ask the user before finalizing.
5. Write one markdown file: `# C4 Analysis of <Project>`, an analysis summary (structure, main packages and responsibilities, external integrations, dependencies), then one section per level with its Mermaid block.

For the diagram syntax per level read the matching `references/c4-*.md`. Teams rarely need more than Context and Container; offer to skip C3/C4.

## Workflow: Bottom-Up (Standard)

When the user requests full C4 documentation:

```
1. Code level    → Analyze all source directories (run in parallel per directory)
2. Component     → Synthesize code docs into logical components
3. Container     → Map components to deployment units + document APIs
4. Context       → Create high-level stakeholder view
```

Run agents in sequence (each level depends on the previous). Within the Code level, multiple directories can be processed in parallel.

## Selective Documentation

Ask the user which level(s) they need if not clear from context:
- Single level: invoke just that agent
- Partial chain: e.g., only Code + Component
- Full chain: all four in order

## Agent Reference Files

When working on a specific level, read the corresponding reference file for full agent instructions, templates, and diagram syntax:

- **Code level** → `references/c4-code.md`
- **Component level** → `references/c4-component.md`
- **Container level** → `references/c4-container.md`
- **Context level** → `references/c4-context.md`

## Output Organization

Suggest placing all documentation in a consistent location:

```
docs/architecture/
├── c4-code-handlers.md       # Code level (one per directory)
├── c4-code-services.md
├── c4-component-api.md       # Component level
├── c4-component-domain.md
├── c4-component.md           # Component index
├── c4-container.md           # Container level
├── api-spec.yaml             # OpenAPI specs (if generated)
└── c4-context.md             # Context level
```

## Invoking the Agents

There are no dedicated `c4-*` agent types. Start a general-purpose subagent (`Agent`, `subagent_type: "general-purpose"`) and tell the agent to read the level's reference file (absolute path inside this skill's `references/` directory) and follow it. Example for Code level:

```
Agent:
  subagent_type: "general-purpose"
  description: "C4 Code level: src/handlers"
  prompt: "Read <skill-dir>/references/c4-code.md and follow its instructions. Analyze the directory src/handlers and create C4 Code-level documentation. Save to docs/architecture/c4-code-handlers.md"
```

## Key Principles

- **Bottom-up**: Code → Component → Container → Context (each level builds on the previous)
- **Parallel Code runs**: Multiple directories can be documented simultaneously
- **Sequential synthesis**: Component, Container, and Context must run after their inputs exist
- **Self-contained**: Each output file should be understandable independently
- **Mermaid diagrams**: Each level has specific diagram types (see reference files)
