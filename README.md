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
    - [Cursor](#cursor)
    - [Codex](#codex)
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
| [`programming-skills`](#programming-skills) | 11 | 18 | 22 | Any — foundation for all plugins |
| [`java`](#java) | 6 | 7 | 12 | Java / Spring Boot |
| [`python`](#python) | 3 | 4 | 20 | Python / Django / FastAPI |
| [`node`](#node) | 3 | 2 | 11 | Node.js / JavaScript / TypeScript |
| [`frontend`](#frontend) | 10 | 2 | 25 | React / Angular / Next.js / Mobile |
| [`devops`](#devops) | 12 | 1 | 21 | CI/CD / Kubernetes / Terraform |
| [`docs`](#docs) | 6 | 5 | 1 | Technical Writing / Documentation |
| [`architecture`](#architecture) | 9 | 6 | 13 | System Design / C4 / ADRs |
| [`workflow`](#workflow) | 0 | 0 | 8 | Development Lifecycle / Any methodology |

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

**11 agents** · **18 commands** · **22 skills**

| Category    | Items |
|-------------|-------|
| 🤖 Agents   | `code-explorer`, `code-reviewer`, `debugger`, `demonstrate-understanding`, `dx-optimizer`, `error-detective`, `legacy-modernizer`, `principal-software-engineer`, `software-engineer`, `tech-debt-remediation-plan`, `test-automator` |
| ⚡ Commands | `/code-design-patterns`, `/code-refactor-clean`, `/code-review`, `/code-review-performance`, `/code-review-refactor`, `/code-review-security`, `/code-tech-debt`, `/debug`, `/debug-error-analysis`, `/debug-error-trace`, `/git-full-review`, `/git-pr-enhance`, `/git-workflow`, `/test-coverage-analysis`, `/test-edge-cases`, `/test-generate-e2e-tests`, `/test-generate-unit-tests` |
| 🧰 Skills   | `anti-duplication`, `api-designer`, `breaking-change-detector`, `clean-architecture`, `clean-code`, `code-review-expert`, `domain-driven-design`, `git-commit`, `git-guardrails`, `multi-reviewer-patterns`, `parallel-debugging`, `parallel-feature-development`, `planning-phase`, `pragmatic-programmer`, `refactoring-patterns`, `software-design-complexity`, `software-design-principles`, `terminal-monitor`, `tests-expert` |

---

### `java` — Java & Spring Boot Development

Agents, commands and skills for Java development with Spring Boot.

**6 agents** · **7 commands** · **10 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `java-architect`, `java-build-resolver`, `java-feature-development`, `java-mcp-developer`, `java-reviewer`, `java-spring-boot` |
| ⚡ Commands | `/create-project`, `/docs`, `/junit`, `/mcp-server-generator`, `/refactoring-extract-method`, `/refactoring-remove-parameter`, `/spring-boot` |
| 🧰 Skills | `java-code-review`, `java-coding-standards`, `java-jackknife`, `java-tools`, `java-performance`, `java-spring-boot-expert`, `java-spring-boot-security`, `java-spring-boot-testing`, `java-spring-boot-verification-loop`, `java-feature-development`, `java-test-log` |

---

### `python` — Modern Python Development

Agents, commands and skills for Python development.

**3 agents** · **4 commands** · **20 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `python-developer`, `python-feature-development`, `python-mcp-developer` |
| ⚡ Commands | `/comment-code-generate-a-tutorial`, `/mcp-server-generator`, `/scaffold` |
| 🧰 Skills | `django-expert`, `python-anti-patterns`, `python-async-patterns`, `python-background-jobs`, `python-code-review`, `python-code-style`, `python-configuration`, `python-design-patterns`, `python-error-handling`, `python-expert`, `python-observability`, `python-packaging`, `python-performance-optimization`, `python-project-structure`, `python-resilience`, `python-resource-management`, `python-testing-patterns`, `python-type-safety`, `temporal-python-testing`, `uv-package-manager`, `python-feature-development` |

---

### `node` — Node.js / JavaScript / TypeScript

Agents, commands and skills for Node.js/JavaScript/TypeScript development.

**3 agents** · **2 commands** · **9 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `javascript-developer`, `node-feature-development`, `typescript-developer` |
| ⚡ Commands | `/mcp-server-generator`, `/setup-pre-commit` |
| 🧰 Skills | `auth-implementation-patterns`, `javascript-coding-standards`, `javascript-expert`, `javascript-modern-patterns`, `javascript-testing-patterns`, `node-tests`, `nodejs-backend-patterns`, `playwright-expert`, `typescript-advanced-types`, `node-feature-development` |

---

### `frontend` — React, Angular, Next.js & Mobile

Agents, commands and skills for frontend development (React, Angular, Next.js, mobile).

**10 agents** · **2 commands** · **25 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `angular-developer`, `frontend-developer`, `ios-developer`, `mobile-developer`, `nextjs-developer`, `nextjs-feature-development`, `react-developer`, `react-feature-development`, `ui-ux-designer`, `ui-visual-validator` |
| ⚡ Commands | `/accessibility-audit`, `/react-component-scaffold` |
| 🧰 Skills | `angular-architect`, `angular-expert`, `angular-new-app`, `chrome-devtools`, `e2e-testing-patterns`, `frontend-design`, `frontend-design-everyday-things`, `frontend-lean-ux`, `frontend-microinteractions`, `frontend-refactoring-ui`, `frontend-screen-reader-testing`, `frontend-top-design`, `frontend-ux-heuristics`, `nestjs-expert`, `nextjs-app-router-patterns`, `nextjs-expert`, `react-expert`, `react-native-architecture`, `react-native-expert`, `react-patterns`, `react-state-management`, `tailwind-design-system`, `wcag-audit-patterns`, `react-feature-development`, `nextjs-feature-development` |

---

### `devops` — Infrastructure, CI/CD & Platform Engineering

Agents, commands and skills for DevOps, infrastructure and platform engineering.

**12 agents** · **1 command** · **21 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `bash-expert`, `deployment-engineer`, `devops-expert`, `devops-troubleshooter`, `github-actions-expert`, `kubernetes-architect`, `kubernetes-expert`, `kubernetes-sre`, `network-engineer`, `observability-engineer`, `posix-shell-developer`, `terraform-expert` |
| ⚡ Commands | `/multi-stage-dockerfile` |
| 🧰 Skills | `bash-defensive-patterns`, `bash-testing-patterns`, `cli-developer`, `cost-optimization`, `deployment-pipeline-design`, `github-actions-templates`, `gitlab-ci-patterns`, `helm-chart-scaffolding`, `hybrid-cloud-networking`, `istio-traffic-management`, `k8s-manifest-generator`, `k8s-security-policies`, `kubernetes-specialist`, `mtls-configuration`, `multi-cloud-architecture`, `release-it`, `secrets-management`, `shellcheck-configuration`, `sre-engineer`, `terraform-engineer`, `terraform-module-library` |

---

### `docs` — Technical Writing & Documentation

Agents, commands and skills for technical writing and documentation generation.

**6 agents** · **5 commands** · **1 skill**

| Category | Items |
|----------|-------|
| 🤖 Agents | `api-documenter`, `documentation-architect`, `mermaid-expert`, `reference-builder`, `technical-writer`, `tutorial-builder` |
| ⚡ Commands | `/code-exemplars-blueprint-generator`, `/code-explain`, `/doc-generate`, `/readme-blueprint-generator`, `/write-coding-standards-from-file` |
| 🧰 Skills | `code-documenter` |

---

### `architecture` — System Design, C4 & ADRs

Agents, commands and skills for software architecture design and documentation.

**9 agents** · **6 commands** · **13 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `api-design-architect`, `architect-plan`, `architect-review`, `backend-architect`, `cloud-architect`, `event-sourcing-architect`, `graphql-architect`, `hybrid-cloud-architect`, `system-architecture-reviewer` |
| ⚡ Commands | `/architecture-elaboration`, `/blueprint-generator`, `/c4-generator`, `/design-api`, `/haiku-doc-generator`, `/system-design` |
| 🧰 Skills | `architecture-data-system-design`, `architecture-decision-records`, `architecture-designer`, `architecture-system-design`, `c4-generator`, `c4-model`, `cloud-architect`, `codebase-improve-architecture`, `event-store-design`, `event-stream-projection-patterns`, `microservices-architect`, `microservices-patterns`, `software-architecture-patterns` |

---

### `workflow` — Development Lifecycle Orchestration

Skills to orchestrate the software development lifecycle — from a raw idea, a Jira issue or a file to implementation. Compatible with any methodology (Scrum, Kanban, Shape Up) and applicable at any granularity: feature, story, or fix.

**0 agents** · **0 commands** · **8 skills**

| Category | Items |
|----------|-------|
| 🧰 Skills | `workflow-explore-idea`, `workflow-specify`, `workflow-plan`, `workflow-implement`, `workflow-factory-run`, `workflow-quick-fix`, `workflow-intake`, `workflow-setup` |

Recommended flow:

```
Raw idea | Jira issue | file ─┬─ small fix ──────────────→ workflow-quick-fix
                              └─ feature → workflow-explore-idea (prd.md) → workflow-specify (spec.md)
                                           → workflow-plan (plan.md) → workflow-implement
                                             (or workflow-factory-run: unattended, Claude Code only;
                                              it can also start from the PRD and open the PR)
(workflow-intake imports the Jira issue / file / pasted content for the skills above;
 workflow-setup configures the doc folders and the CLAUDE.md pointers once per project)
```

Documents are saved in `.specs/features/<date>-<name>/`: `prd.md` (journeys, business rules, validation criteria), `codebase-analysis.md`, `spec.md` (use cases, Given/When/Then test scenarios, contracts), `architecture.md` (large features only) and `plan.md`.

**Agentic software factory:** `workflow-factory-run` drives `wfactory`, a deterministic orchestrator that takes a feature from a PRD, a spec or a plan to a pull request with headless agents (a worktree, tests and review per unit). It also runs from a terminal, with a local dashboard to follow every run:

```bash
./install_factory.sh                    # once: puts wfactory on the PATH
wfactory run .specs/features/<folder>   # after `wfactory init <folder>`
wfactory dashboard --open               # kanban of every run: live traces, docs, answer, approve
```

See the [factory README](plugins/workflow/factory/README.md) for the flow, the gates and the dashboard.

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
- `validate-skills.py` — validates skill structure, YAML frontmatter and cross-references. Run before releases to prevent broken skills from being published.
  ```sh
  python scripts/validate-skills.py                      # run all checks
  python scripts/validate-skills.py --check yaml         # YAML checks only
  python scripts/validate-skills.py --skill react-expert # single skill
  python scripts/validate-skills.py --format json        # JSON output for CI
  ```
- `shared/` — canonical copies of the bash scripts that skills run instead of re-deriving deterministic steps: `feature-session.sh` (session state of the `*-feature-development` skills), `verify.sh` (quality gates with real exit codes, test counts and coverage) and `worktree.sh` (the feature worktree of `workflow-implement --worktree`, on any host). Plugins are installed separately, so each skill ships its own copy in `<skill>/scripts/`.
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

