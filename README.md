# software-engineering-skills

![GitHub Stars](https://img.shields.io/github/stars/wesleyegberto/software-engineering-skills?style=flat-square)
![License](https://img.shields.io/github/license/wesleyegberto/software-engineering-skills?style=flat-square)
![Claude Code](https://img.shields.io/badge/Claude%20Code-plugin-blue?style=flat-square)

Collection of agents, commands and skills for software engineering.

Some skills were collected from authors listed in the [Resources section](#resources) and some were crafted from study notes and practical examples.

> The goal is to enable any agent to develop software using the industry's consolidated knowledge.

Plugins are available for specific stacks: Java, Node.js, Python, Angular, React, DevOps tooling, and more.

> [!NOTE]
> All plugins depend on `programming-skills` as a base. Install it first before any other plugin.

## Table of Contents

- [software-engineering-skills](#software-engineering-skills)
  - [Table of Contents](#table-of-contents)
  - [Concepts](#concepts)
  - [Structure](#structure)
  - [Quick Plugin Reference](#quick-plugin-reference)
  - [Install](#install)
    - [Claude Code](#claude-code)
    - [Antigravity](#antigravity)
    - [Cursor](#cursor)
    - [Codex](#codex)
    - [Claude Code tools on other hosts](#claude-code-tools-on-other-hosts)
  - [Usage](#usage)
  - [Plugins](#plugins)
    - [Agent Colors](#agent-colors)
    - [`programming-skills` — Foundation for All Stacks](#programming-skills--foundation-for-all-stacks)
    - [`java` — Java \& Spring Boot Development](#java--java--spring-boot-development)
    - [`python` — Modern Python Development](#python--modern-python-development)
    - [`node` — Node.js / JavaScript / TypeScript](#node--nodejs--javascript--typescript)
    - [`frontend` — React, Angular, Next.js \& Mobile](#frontend--react-angular-nextjs--mobile)
    - [`devops` — Infrastructure, CI/CD \& Platform Engineering](#devops--infrastructure-cicd--platform-engineering)
    - [`docs` — Technical Writing \& Documentation](#docs--technical-writing--documentation)
    - [`architecture` — System Design, C4 \& ADRs](#architecture--system-design-c4--adrs)
    - [`workflow` — Development Lifecycle Orchestration](#workflow--development-lifecycle-orchestration)
  - [Recommendations](#recommendations)
    - [Elephant-Goldfish Model (EGM)](#elephant-goldfish-model-egm)
    - [Archify](#archify)
  - [Scripts](#scripts)
  - [Contributing](#contributing)
  - [Resources](#resources)

## Concepts

| | Concept | Description | How to invoke |
|-|---------|-------------|---------------|
| 🤖 | **Agent** | Specialized AI persona with focused expertise | `@agent-name` in Claude Code |
| ⚡ | **Command** | Slash command that triggers a pre-built workflow | `/command-name` |
| 🧰 | **Skill** | Reusable knowledge prompt that guides agent behavior on a specific topic | Referenced in conversation context |

## Structure

Each plugin follows the same directory layout:

```
plugins/<plugin-name>/
├── agents/     # Specialized agent definitions (.agent.md)
├── commands/   # Slash commands (/command-name)
└── skills/     # Reusable knowledge prompts
```

Plugin dependency:

```
programming-skills  (base — required by all)
├── java
├── python
├── node
├── frontend
├── devops
├── docs
├── architecture
└── workflow
```

## Quick Plugin Reference

| Plugin | 🤖 Agents | ⚡ Commands | 🧰 Skills | Stack |
|--------|:---------:|:----------:|:---------:|-------|
| [`programming-skills`](#programming-skills--foundation-for-all-stacks) | 11 | 18 | 26 | Any — foundation for all plugins |
| [`java`](#java--java--spring-boot-development) | 5 | 7 | 12 | Java / Spring Boot |
| [`python`](#python--modern-python-development) | 2 | 3 | 21 | Python / Django / FastAPI |
| [`node`](#node--nodejs--javascript--typescript) | 1 | 2 | 7 | Node.js / JavaScript / TypeScript |
| [`frontend`](#frontend--react-angular-nextjs--mobile) | 4 | 2 | 19 | React / Angular / Next.js / Mobile |
| [`devops`](#devops--infrastructure-cicd--platform-engineering) | 10 | 1 | 20 | CI/CD / Kubernetes / Terraform |
| [`docs`](#docs--technical-writing--documentation) | 1 | 6 | 2 | Technical Writing / Documentation |
| [`architecture`](#architecture--system-design-c4--adrs) | 5 | 6 | 9 | System Design / C4 / ADRs |
| [`workflow`](#workflow--development-lifecycle-orchestration) | 1 | 2 | 9 | Development Lifecycle / Any methodology |

## Install

### Claude Code

To try without installing:

```sh
claude --plugin-dir ./software-engineering-skills/plugins/<plugin-name>
```

To install as a plugin, run the Claude Code command:

```sh
# Remote
claude plugin marketplace add https://github.com/wesleyegberto/software-engineering-skills.git

# Local path
git clone https://github.com/wesleyegberto/software-engineering-skills.git
claude plugin marketplace add ./software-engineering-skills

# Install a specific plugin
claude plugin install programming-skills@software-engineering-skills
claude plugin install java@software-engineering-skills
claude plugin install python@software-engineering-skills
claude plugin install node@software-engineering-skills
claude plugin install frontend@software-engineering-skills
claude plugin install devops@software-engineering-skills
claude plugin install docs@software-engineering-skills
claude plugin install architecture@software-engineering-skills
claude plugin install workflow@software-engineering-skills
```

### Antigravity

```bash
git clone https://github.com/wesleyegberto/software-engineering-skills.git
cd software-engineering-skills
./install_antigravity.sh
```

Antigravity loads the agents from the plugin, but an unknown tool name in an agent's `tools:` can hang the subagent and `model:` accepts only `inherit`/`flash`/`pro`. The installer runs `scripts/setup-agents.py --target antigravity`, which stages each plugin in `build/antigravity/<plugin>/` with the agents' frontmatter reduced to `name` and `description`, and installs the staged copies. Run it again after pulling changes.

### Cursor

Each plugin has a `.cursor-plugin/plugin.json` and the repo has a `.cursor-plugin/marketplace.json`. Cursor reads the agents as they are: it ignores `tools:` and honours `readonly: true`, which the read-only agents declare.

```bash
git clone https://github.com/wesleyegberto/software-engineering-skills.git

# Local install (symlinks into ~/.cursor/plugins/local), then reload the Cursor window
./install_cursor.sh
```

### Codex

Each plugin has a `.codex-plugin/plugin.json` and the marketplace lives in `.agents/plugins/marketplace.json`. Codex plugins load only **skills**; commands are not supported, and the agents are installed separately as Codex custom agents.

```bash
git clone https://github.com/wesleyegberto/software-engineering-skills.git
cd software-engineering-skills
./install_codex.sh   # adds the marketplace and writes the agents to ~/.codex/agents/*.toml
```

`scripts/setup-agents.py --target codex` converts each `plugins/<plugin>/agents/*.md` into a custom agent TOML (`name`, `description`, `developer_instructions`; `features.shell_tool = false` when the agent has no `Bash`). It only overwrites files it generated itself. Run it again after pulling changes.

Then run `/plugins` in Codex and install the desired plugins (`programming-skills` first).

> [!NOTE]
> Cursor/Codex manifests are generated from `.claude-plugin/plugin.json`. After changing a plugin's metadata, run `python3 scripts/generate-manifests.py`.

### Claude Code tools on other hosts

Skills, commands and agents are written as prose that works on any host, with the Claude Code tool as a hint in parentheses: "ask the user (`AskUserQuestion`)", "start the `code-reviewer` subagent (`Agent`)", "load the `x` skill (`Skill`)", "stop the agent (`TaskStop`)". Subagent specs use an `Agent:` block with `subagent_type: "plugin:name"`, and plan-mode rules sit on their own line.

- Claude Code, Cursor and Codex read the source as it is; the hints cost a few tokens and the prose still reads correctly.
- For Codex agents and for every file staged for Antigravity, `scripts/setup-agents.py` runs `scripts/tool_hints.py`, which removes the hints and the plan-mode lines, rewrites the `Agent:` blocks to `Subagent:` / `agent: "name"`, drops the `plugin:` prefixes (other hosts name agents and skills without them) and adds one line on running subagent steps inline when the host has no subagents.
- `scripts/tool_hints.py --check` (also run by `scripts/sync-shared.sh --check`) fails when a file names a Claude Code tool outside these forms. `python3 scripts/tool_hints.py <file>` prints a file as the other hosts get it.

## Usage

After installation, you can invoke agents, commands and skills directly in Claude Code:

```
# Invoke a specialized agent
@java-reviewer please review this PR for security issues

# Run a slash command
/debug
/junit UserServiceTest

# Ask Claude to use a skill's knowledge
Use the clean-architecture skill to evaluate this module structure
```

## Plugins

### Agent Colors

The agent color is defined as follows:

- 🔵 `blue`: planner
- 🟡 `yellow`: worker
- 🟢 `green`: reviewer
- 🔴 `red`: problem solver

### `programming-skills` — Foundation for All Stacks

Foundation plugin with general software engineering knowledge. All other plugins build on top of this one.

**11 agents** · **18 commands** · **26 skills**

| Category    | Items |
|-------------|-------|
| 🤖 Agents   | `code-explorer`, `code-reviewer`, `comment-auditor`, `debugger`, `demonstrate-understanding`, `dx-optimizer`, `legacy-modernizer`, `principal-software-engineer`, `software-engineer`, `tech-debt-remediation-plan`, `test-automator` |
| ⚡ Commands | `/code-design-patterns`, `/code-refactor-clean`, `/code-review`, `/code-review-performance`, `/code-review-refactor`, `/code-review-security`, `/code-tech-debt`, `/debug`, `/debug-error-analysis`, `/debug-error-trace`, `/git-full-review`, `/git-pr-enhance`, `/git-workflow`, `/restate`, `/test-coverage-analysis`, `/test-edge-cases`, `/test-generate-e2e-tests`, `/test-generate-unit-tests` |
| 🧰 Skills   | `anti-duplication`, `api-designer`, `breaking-change-detector`, `build-the-lever`, `clean-architecture`, `clean-code`, `coding-discipline`, `code-review-expert`, `domain-driven-design`, `encode-lessons-in-structure`, `fan-out-patterns`, `feature-development`, `git-commit`, `git-guardrails`, `multi-reviewer-patterns`, `parallel-debugging`, `parallel-feature-development`, `performance-measurement`, `planning-phase`, `pragmatic-programmer`, `project-verification`, `refactoring-patterns`, `software-design-complexity`, `software-design-principles`, `terminal-monitor`, `tests-expert` |

---

### `java` — Java & Spring Boot Development

Agents, commands and skills for Java development with Spring Boot.

**5 agents** · **7 commands** · **12 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `java-architect`, `java-build-resolver`, `java-developer`, `java-mcp-developer`, `java-reviewer` |
| ⚡ Commands | `/create-project`, `/docs`, `/junit`, `/mcp-server-generator`, `/refactoring-extract-method`, `/refactoring-remove-parameter`, `/spring-boot` |
| 🧰 Skills | `java-code-review`, `java-coding-standards`, `java-feature-development`, `java-jackknife`, `java-performance`, `java-spring-boot-expert`, `java-spring-boot-security`, `java-spring-boot-testing`, `java-spring-boot-verification-loop`, `java-test-log`, `java-tools`, `java-verification-suite` |

---

### `python` — Modern Python Development

Agents, commands and skills for Python development.

**2 agents** · **3 commands** · **21 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `python-developer`, `python-mcp-developer` |
| ⚡ Commands | `/comment-code-generate-a-tutorial`, `/mcp-server-generator`, `/scaffold` |
| 🧰 Skills | `django-expert`, `python-anti-patterns`, `python-async-patterns`, `python-background-jobs`, `python-code-review`, `python-code-style`, `python-configuration`, `python-design-patterns`, `python-error-handling`, `python-expert`, `python-feature-development`, `python-observability`, `python-packaging`, `python-performance-optimization`, `python-project-structure`, `python-resilience`, `python-resource-management`, `python-testing-patterns`, `python-type-safety`, `temporal-python-testing`, `uv-package-manager` |

---

### `node` — Node.js / JavaScript / TypeScript

Agents, commands and skills for Node.js/JavaScript/TypeScript development.

**1 agent** · **2 commands** · **7 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `node-developer` |
| ⚡ Commands | `/mcp-server-generator`, `/setup-pre-commit` |
| 🧰 Skills | `auth-implementation-patterns`, `javascript-expert`, `javascript-testing-patterns`, `node-feature-development`, `nodejs-backend-patterns`, `playwright-expert`, `typescript-advanced-types` |

---

### `frontend` — React, Angular, Next.js & Mobile

Agents, commands and skills for frontend development (React, Angular, Next.js, mobile).

**4 agents** · **2 commands** · **19 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `frontend-developer`, `mobile-developer`, `ui-ux-designer`, `ui-visual-validator` |
| ⚡ Commands | `/accessibility-audit`, `/react-component-scaffold` |
| 🧰 Skills | `angular-expert`, `chrome-devtools`, `e2e-testing-patterns`, `frontend-design`, `frontend-design-everyday-things`, `frontend-lean-ux`, `frontend-microinteractions`, `frontend-refactoring-ui`, `frontend-screen-reader-testing`, `frontend-ux-heuristics`, `mobile-development`, `nestjs-expert`, `nextjs-expert`, `nextjs-feature-development`, `react-expert`, `react-feature-development`, `react-native-expert`, `tailwind-design-system`, `wcag-audit-patterns` |

---

### `devops` — Infrastructure, CI/CD & Platform Engineering

Agents, commands and skills for DevOps, infrastructure and platform engineering.

**10 agents** · **1 command** · **20 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `deployment-engineer`, `devops-expert`, `devops-troubleshooter`, `github-actions-expert`, `kubernetes-architect`, `kubernetes-sre`, `network-engineer`, `observability-engineer`, `shell-expert`, `terraform-expert` |
| ⚡ Commands | `/multi-stage-dockerfile` |
| 🧰 Skills | `bash-defensive-patterns`, `bash-testing-patterns`, `cli-developer`, `cost-optimization`, `deployment-pipeline-design`, `github-actions-templates`, `gitlab-ci-patterns`, `helm-chart-scaffolding`, `hybrid-cloud-networking`, `istio-traffic-management`, `k8s-manifest-generator`, `k8s-security-policies`, `kubernetes-specialist`, `mtls-configuration`, `release-it`, `secrets-management`, `shellcheck-configuration`, `sre-engineer`, `terraform-engineer`, `terraform-module-library` |

---

### `docs` — Technical Writing & Documentation

Agents, commands and skills for technical writing and documentation generation.

**1 agent** · **6 commands** · **2 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `technical-writer` |
| ⚡ Commands | `/code-exemplars-blueprint-generator`, `/code-explain`, `/doc-generate`, `/doc-review`, `/readme-blueprint-generator`, `/write-coding-standards-from-file` |
| 🧰 Skills | `code-documenter`, `technical-writing` |

---

### `architecture` — System Design, C4 & ADRs

Agents, commands and skills for software architecture design and documentation.

**5 agents** · **6 commands** · **9 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `api-design-architect`, `architect-review`, `architecture-plan`, `backend-architect`, `cloud-architect-planner` |
| ⚡ Commands | `/architecture-elaboration`, `/blueprint-generator`, `/c4-generator`, `/design-api`, `/haiku-doc-generator`, `/system-design` |
| 🧰 Skills | `architecture-data-system-design`, `architecture-decision-records`, `c4-model`, `cloud-architect`, `codebase-improve-architecture`, `event-store-design`, `event-stream-projection-patterns`, `microservices-architect`, `system-design-architect` |

---

### `workflow` — Development Lifecycle Orchestration

Skills to orchestrate the software development lifecycle — from a raw idea, a Jira issue or a file to implementation. Compatible with any methodology (Scrum, Kanban, Shape Up) and applicable at any granularity: feature, story, or fix. It also ships the **workflow factory** (`wfactory`), which runs the whole flow unattended on Claude Code.

**1 agent** · **2 commands** · **9 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `factory-conductor` (discovery in a tmux pane and the factory from one terminal: `wfc`) |
| ⚡ Commands | `/recall`, `/catch-up` |
| 🧰 Skills | `workflow-explore-idea`, `workflow-specify`, `workflow-plan`, `workflow-implement`, `workflow-verify`, `workflow-factory`, `workflow-quick-fix`, `workflow-intake`, `workflow-setup` |

| Skill | What it does |
|-------|--------------|
| `workflow-intake` | Imports a Jira issue, a file or pasted content into a feature folder |
| `workflow-explore-idea` | Turns an idea into `prd.md` (journeys, business rules, validation criteria) |
| `workflow-specify` | Analyzes the codebase (`codebase-analysis.md`, with a `## Projects` table: folder, stack, test command) and writes `spec.md` (+ `architecture.md` for large features) |
| `workflow-plan` | Writes `plan.md`: enablers and stories, dependencies, the scenarios each unit delivers and, in a monorepo, the `**Project:**` of each unit |
| `workflow-implement` | Implements the plan with one agent per unit; detects the stack and, in a monorepo, each project (`verify.sh --project`) |
| `workflow-verify` | Reviews a unit or the whole feature against the PRD and the spec (used by `workflow-implement` and the factory) |
| `workflow-factory` | Runs and configures the factory: takes a feature to a pull request unattended (Claude Code only), and maps the plugins, skills and MCP servers each agent loads by stack, task and project |
| `workflow-quick-fix` | Fixes a small bug without the full flow |
| `workflow-setup` | One-time project setup: doc folders, `CLAUDE.md` pointers and the factory folder in `.gitignore` |

Recommended flow:

```
Raw idea | Jira issue | file ─┬─ small fix ──────────────→ workflow-quick-fix
                              └─ feature → workflow-explore-idea (prd.md) → workflow-specify (spec.md)
                                           → workflow-plan (plan.md) → workflow-implement
                                             (or workflow-factory: unattended, Claude Code only; `wfc` drives discovery and factory;
                                              it can also start from the PRD and open the PR)
(workflow-intake imports the Jira issue / file / pasted content for the skills above;
 workflow-setup configures the doc folders and the CLAUDE.md pointers once per project)
```

Documents are saved in `.specs/features/<date>-<name>/`: `prd.md` (journeys, business rules, validation criteria), `codebase-analysis.md`, `spec.md` (use cases, Given/When/Then test scenarios tagged `[unit]`, `[integration]`, `[e2e]` or `[manual]`, contracts), `architecture.md` (large features only) and `plan.md`.

**Monorepo:** the analysis records the projects of the repository (`backend`, `apps/web`... the folder names are yours; the stack comes from the build file: Java, Node, Next.js, React, Angular, Python, Ruby, PHP, Go, Rust, .NET), each unit of the plan names its project, and the tests, the validation checks and the final review run per project.

**Agentic software factory:** `workflow-factory` drives `wfactory`, a deterministic orchestrator that takes a feature from a PRD, a spec or a plan to a pull request with headless agents (a worktree, tests, validation checks and review per unit). It also runs from a terminal, with a local dashboard to follow every run (cost of each unit and of the whole development on hover):

```bash
./install_factory.sh                    # once: puts wfactory on the PATH
wfactory resolve init --classify        # optional: map your skills / MCP servers to stacks and tasks
wfactory init .specs/features/<folder>  # records the projects, the tests and the .gitignore block
wfactory run .specs/features/<folder>
wfactory dashboard --open               # kanban of every run: live traces, docs, answer, approve
```

| Command | Purpose |
|---------|---------|
| `init`, `run`, `status`, `approve`, `answer`, `reset`, `next`, `run-unit`, `clean`, `check` | Create and drive a run, its gates and single units |
| `resolve show\|init\|suggest` | Show or write what each agent loads, by stack, task and project (`--classify` has a cheap model map your skills and MCP servers) |
| `stacks [stack]` | Profile of a stack (team, delivery, test rules, gates) |
| `dashboard` | Local kanban board of every registered feature |

See the [factory README](plugins/workflow/factory/README.md) for the flow, the gates, the monorepo support, the resolution of skills and the dashboard.

For detailed usage of each skill in any workflow, see the [Workflow Plugin README](plugins/workflow/README.md).

---

## Recommendations

Third-party plugins that complement this repository and are worth installing alongside it.

### Elephant-Goldfish Model (EGM)

[EGM](https://github.com/google/elephant-goldfish-model) is an open-source Google plugin to help with **system design** and to **review what already exists**. Its idea: *design with an elephant, review with a goldfish*.

- **Elephant** — the AI assistant holds the project context and drafts the specification.
- **Goldfish** — fresh reviewer subagents read the draft and the referenced source without the earlier conversation, exposing unstated assumptions and blind spots.
- **You** — make the architectural trade-offs and approve the specification before implementation.

```sh
claude plugin marketplace add google/elephant-goldfish-model
claude plugin install egm@egm
```

Start a new session after installing. Main entry points:

| Command | Purpose |
|---------|---------|
| `/egm-brainstorm` | Explore an idea and its trade-offs; saves a `concepts_brief.md` |
| `/egm-draft` | Turn the brief into a `design_draft.md`, pausing for feedback per section |
| `/egm-review <path>` | Review a design doc, README or PR plan against the live code |
| `/egm:egm-drift-report <folder>` | Compare docs in a folder with the current source and report divergences |

It pairs well with the [`architecture`](#architecture--system-design-c4--adrs) and [`workflow`](#workflow--development-lifecycle-orchestration) plugins: use EGM to design or audit a system, then feed the result into `/workflow-specify`.

### Archify

[Archify](https://github.com/tt-a1i/archify) is an open-source (Apache-2.0) agent skill that turns an idea, a plan or a codebase into an **interactive, self-contained HTML diagram** or a one-page answer. It supports architecture, workflow, sequence, data flow, lifecycle, ERD, class, tree, timeline and waterfall diagrams, plus an *Architecture Diagnosis* mode (module coupling, dependency cycles, hotspots), and guided story videos. It works with Claude Code, Codex, Cursor, OpenCode and GitHub Copilot.

```sh
npx -y skills@latest add https://archify.si --skill archify --agent claude-code --global --copy --yes
```

Alternatively, ask the agent: *"Install Archify for me by reading https://raw.githubusercontent.com/tt-a1i/archify/main/llms.txt"*.

Invoke it with `/archify` or by naming Archify in a prompt.

Example prompts:

- `Analyze this repository, then use archify to create a high-level runtime architecture diagram.`
- `Use archify Code Analysis on this repository: show module coupling, dependency cycles and hotspots.`
- `Use Archify to draw: Browser -> API -> Redis cache -> PostgreSQL fallback.`

It pairs well with the [`architecture`](#architecture--system-design-c4--adrs) and [`workflow`](#workflow--development-lifecycle-orchestration) plugins: use Archify to visualize the current architecture before `/workflow-specify`.

---

## Scripts

The `scripts/` directory contains utilities for maintaining the repository:

- `validate-markdown.py` — validates markdown formatting across skill files.
- `validate-skills.py` — validates skill structure, YAML frontmatter and cross-references, and the `model:` pinned in each agent's frontmatter (an ID that is neither `inherit` nor a known model ID fails; an ID a newer model has superseded warns, so pins do not go stale silently after a release). The known IDs live in `CURRENT_MODEL_IDS` and `SUPERSEDED_MODEL_IDS` at the top of the script: update them when a new model ships. Run before releases to prevent broken skills from being published.
  ```sh
  python scripts/validate-skills.py                      # run all checks
  python scripts/validate-skills.py --check agents       # agent model pins only
  python scripts/validate-skills.py --check yaml         # YAML checks only
  python scripts/validate-skills.py --skill react-expert # single skill
  python scripts/validate-skills.py --format json        # JSON output for CI
  ```
- `shared/` — canonical copies of the bash scripts that skills run instead of re-deriving deterministic steps: `feature-session.sh` (session state of the `*-feature-development` skills), `verify.sh` (quality gates with real exit codes, test counts and coverage, for Java, Node, Next.js, React, Angular, Python, Ruby, PHP, Go, Rust and .NET; in a monorepo it finds the projects and `--project <folder>` verifies one) and `worktree.sh` (the feature worktree of `workflow-implement --worktree`, on any host), plus `references/workflow-inputs.md` (how the feature-development skills find existing documentation before interviewing). Plugins are installed separately, so each skill ships its own copy in `<skill>/scripts/`.
- `sync-shared.sh` — copies `scripts/shared/` into the skills that use them; `--check` fails when a copy is out of date or a Claude Code tool is named outside the canonical hint forms (`tool_hints.py --check`). Run it after editing anything in `scripts/shared/`. Maintenance guide (commands, state format, gates per stack, how to extend and test): [`scripts/shared/README.md`](scripts/shared/README.md).

- `tool_hints.py` — lints the Claude Code tool hints (`--check`) and strips them for the other hosts (see [Claude Code tools on other hosts](#claude-code-tools-on-other-hosts)).
- `setup-agents.py` — installs the agents on hosts that need another format, with the tool hints stripped: `--target codex` writes Codex custom agents to `~/.codex/agents/`, `--target antigravity` stages the plugins in `build/antigravity/`. Called by `install_codex.sh` and `install_antigravity.sh`.

Original scripts are available [here](https://github.com/Jeffallan/claude-skills/tree/main/scripts)

## Contributing

Contributions are welcome! To add a new skill, agent or command:

1. Follow the directory layout described in [Structure](#structure).
2. Add the new item under the appropriate plugin in `plugins/<plugin-name>/`.
3. Run the validation scripts before opening a PR:
   ```sh
   python scripts/validate-markdown.py
   python scripts/validate-skills.py
   scripts/sync-shared.sh --check
   ```
4. Update the plugin table in this README to reflect the new item and its count.

## Resources

- [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)

Credits and references used.

- [Jeffallan](https://github.com/Jeffallan/claude-skills)
- [Wondelai](https://github.com/wondelai/skills)
- [Everything Claude Code](https://github.com/affaan-m/everything-claude-code)
- [Claude How-To](https://github.com/luongnv89/claude-howto)
- [Angular Skills](https://github.com/angular/skills)
- [Danvega](https://github.com/danvega/skills)
- [pstack by Lauren Tan (poteto)](https://github.com/cursor/plugins/tree/main/pstack): `coding-discipline`, `build-the-lever`, `encode-lessons-in-structure`, `performance-measurement`, `fan-out-patterns`, `project-verification`, `technical-writing` and `breaking-change-detector` (blast radius reference) and many reference sections
- [Andrej Karpathy skills by forrestchang](https://github.com/forrestchang/andrej-karpathy-skills): `coding-discipline`
