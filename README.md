<div align="center">

<img src="docs/assets/banner.svg" alt="software-engineering-skills: agents, commands and skills that make AI coding agents work the way experienced engineers do" width="100%">

![GitHub Stars](https://img.shields.io/github/stars/wesleyegberto/software-engineering-skills?style=flat-square) ![License](https://img.shields.io/github/license/wesleyegberto/software-engineering-skills?style=flat-square)

![Claude Code](https://img.shields.io/badge/Claude%20Code-plugin-black?style=flat-square) ![Cursor](https://img.shields.io/badge/Cursor-plugin-black?style=flat-square) ![Codex](https://img.shields.io/badge/Codex-plugin-black?style=flat-square) ![Antigravity](https://img.shields.io/badge/Antigravity-plugin-black?style=flat-square)

![Agents](https://img.shields.io/badge/🤖_agents-40-1f6feb?style=flat-square) ![Commands](https://img.shields.io/badge/⚡_commands-47-d29922?style=flat-square) ![Skills](https://img.shields.io/badge/🧰_skills-125-2da44e?style=flat-square)

[Why](#why-a-harness) · [Quick start](#quick-start) · [Plugins](#quick-plugin-reference) · [Workflow](#workflow--development-lifecycle-orchestration) · [Install](#install) · [Contributing](#contributing)

</div>

> AI doesn't fix a team; it amplifies what's already there.

An agent writes code fast, but without guidance the result changes from run to run. This collection gives it the industry's consolidated knowledge (clean code, DDD, testing, security, architecture, DevOps) and a repeatable lifecycle that takes a raw idea to a pull request.

- 🧱 **A base for any stack:** code review, debugging, tests, refactoring and design principles.
- 🧩 **Plugins per stack:** Java / Spring Boot, Python, Node.js / TypeScript, React / Angular / Next.js / mobile, DevOps, docs and architecture.
- 🔄 **A workflow for the whole lifecycle:** idea, PRD, spec, plan and implementation, interactive or autonomous.
- 🖥️ **Works on** Claude Code, Cursor, Codex and Antigravity.

```mermaid
flowchart LR
    A[Idea, Jira issue<br/>or file] --> B[PRD]
    B --> C[Spec]
    C --> D[Plan]
    D --> E[Implementation<br/><small>one agent per unit</small>]
    E --> F[Verification]
    F --> G[Pull request]
```

Some skills were collected from authors listed in the [Resources section](#resources) and some were crafted from my experience.

## Why a harness

An agent can write more code in an hour than a person can review in a week. When output grows and review capacity does not, quality drops in silence: changes get approved without being read, or review becomes the bottleneck and the speed gain disappears. The scarce resource is no longer code. It is **human attention**.

More prompting does not fix this. What fixes it is structure around the agent, a **harness**, that makes the output reliable before a person looks at it and points the person to the few places where judgment matters. This project builds that structure from five layers, mapped in [The workflow as a harness](docs/harness.md).

<p align="center"><img src="docs/assets/harness-setup.svg" alt="The workflow plugin runs five phases in a fixed order: explore idea (prd.md), specify (spec.md), plan (plan.md), implement (code) and verify (acceptance matrix), with gates at the spec, the plan and the verification. In each phase it calls on specialists from the other plugins: code-explorer, ui-ux-designer and system-design-architect when specifying; the java, python or frontend developer agent, or feature-development for other stacks, when implementing; code-review-expert, java-code-review and project-verification when verifying. The workflow factory runs the same line unattended: a plain-code orchestrator starts one agent per unit, loops on failed tests and requested changes, and waits for you at the gates." width="100%"></p>

## Quick start

Install the base plugin and the plugin of your stack, see [Install](#install).

Then try:

```
# Ask Claude to use a skill's knowledge
Use the clean-architecture skill to evaluate this module structure

# Invoke a specialized agent
@java-reviewer please review this PR for security issues

# Run a slash command
/debug authentication error
/junit UserServiceTest

# Start the workflow
/workflow-explore-idea  Let users export their orders as CSV
```


## What do you want to do?

| I want to... | Use | Plugin |
|--------------|-----|--------|
| Review a change | `/code-review`, `@code-reviewer` (Java: `@java-reviewer`) | `programming-skills`, `java` |
| Find the cause of a bug | `/debug`, `@debugger` | `programming-skills` |
| Fix something small | `/workflow-quick-fix` | `workflow` |
| Build a feature from an idea | `/workflow-explore-idea` | `workflow` |
| Generate tests | `/test-generate-unit`, `@test-automator` | `programming-skills` |
| Design a system or an API | `/system-design`, `/c4-generator`, `@architect-review` | `architecture` |
| Write or review infrastructure | `@terraform-expert`, `@kubernetes-sre`, `@github-actions-expert` | `devops` |
| Write or review docs | `/doc-generate`, `/doc-review` | `docs` |

## Supported hosts

| Host | What it loads | Limits |
|------|---------------|--------|
| Claude Code | Skills, commands, agents and the factory | None. This is the reference host. |
| Cursor | The plugin: skills, commands and agents | The agents' `tools:` is ignored. No factory. |
| Codex | Skills, and the agents as custom agents (`install_codex.sh`) | No commands and no factory. |
| Antigravity | The plugin, with the agents' frontmatter reduced (`install_antigravity.sh`) | No factory. |

## Concepts

| | Concept | Description | How to invoke |
|-|---------|-------------|---------------|
| 🤖 | **Agent** | Specialized AI persona with focused expertise and a defined process when needed | `@agent-name` in Claude Code |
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

<details>
<summary>Show the install steps for Claude Code, Antigravity, Cursor and Codex</summary>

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
> Cursor, Codex and Antigravity manifests are generated from `.claude-plugin/plugin.json`. After changing a plugin's metadata, run `python3 scripts/generate-manifests.py`.

### Claude Code tools on other hosts

Skills, commands and agents are written as prose that works on any host, with the Claude Code tool as a hint in parentheses: "ask the user (`AskUserQuestion`)", "start the `code-reviewer` subagent (`Agent`)", "load the `x` skill (`Skill`)", "stop the agent (`TaskStop`)". Subagent specs use an `Agent:` block with `subagent_type: "plugin:name"`, and plan-mode rules sit on their own line.

- Claude Code, Cursor and Codex read the source as it is; the hints cost a few tokens and the prose still reads correctly.
- For Codex agents and for every file staged for Antigravity, `scripts/setup-agents.py` runs `scripts/tool_hints.py`, which removes the hints and the plan-mode lines, rewrites the `Agent:` blocks to `Subagent:` / `agent: "name"`, drops the `plugin:` prefixes (other hosts name agents and skills without them) and adds one line on running subagent steps inline when the host has no subagents.
- `scripts/tool_hints.py --check` (also run by `scripts/sync-shared.sh --check`) fails when a file names a Claude Code tool outside these forms. `python3 scripts/tool_hints.py <file>` prints a file as the other hosts get it.

</details>

## Plugins

### Agent Colors

Claude Code shows each agent in the color of its role, so you can tell who is planning, writing, reviewing or debugging when several agents run at once. The color does not change how the agent behaves.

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
| ⚡ Commands | `/code-design-patterns`, `/code-refactor-clean`, `/code-review`, `/code-review-performance`, `/code-review-refactor`, `/code-review-security`, `/code-tech-debt`, `/debug`, `/debug-error-analysis`, `/debug-error-trace`, `/git-full-review`, `/git-pr-enhance`, `/git-workflow`, `/restate`, `/test-coverage-analysis`, `/test-edge-cases`, `/test-generate-e2e`, `/test-generate-unit` |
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

Skills that take work from a raw idea, a Jira issue or a file to implementation, with the same lifecycle every time: PRD, spec, plan, implementation and verification. It fits any methodology (Scrum, Kanban, Shape Up) and any size: a feature, a story or a fix.

**1 agent** · **2 commands** · **9 skills**

| Category | Items |
|----------|-------|
| 🤖 Agents | `factory-conductor` (discovery in a tmux pane and the factory from one terminal: `wfc`) |
| ⚡ Commands | `/recall`, `/catch-up` |
| 🧰 Skills | `workflow-explore-idea`, `workflow-specify`, `workflow-plan`, `workflow-implement`, `workflow-verify`, `workflow-factory`, `workflow-quick-fix`, `workflow-intake`, `workflow-setup` |

#### Interactive x Autonomous (the factory)

**Two ways to run it.** The documents are the same in both (`prd.md`, `spec.md`, `plan.md`), so you can start in one and finish in the other.

| | **Interactive** (you in the loop) | **Autonomous** (the factory) |
|---|---|---|
| Commands | `/workflow-explore-idea` → `/workflow-specify` → `/workflow-plan` → `/workflow-implement` | `/workflow-factory` or `wfactory` |
| Features per session | One at a time | Many at once: the factory runs several features in parallel, and one session (`wfc`) follows them all |
| Runs | In your session, one agent per unit | In the background, headless agents, one git branch per unit |
| You | Answer interviews, approve each document, watch the agents | Approve a few gates (spec, plan, pull request) and follow the dashboard |
| Ends with | Changes in your working tree. You commit. | A pull request |
| Needs | Claude Code, Cursor, Codex or Antigravity | Claude Code, `uv`, `git` and `gh` |

Start in interactive mode. Use the factory when you already have an approved PRD, spec or plan and want it built without supervision.

<p align="center"><img src="plugins/workflow/img/flow.svg" alt="Recommended flow. An idea, a Jira issue, a file, pasted content or a small fix enters. A small change goes to workflow-quick-fix: reproduce, write a test, fix, run the tests. A large one goes to explore-idea (prd.md), then specify (spec.md, plus architecture.md for large and extra-large features), then plan (plan.md), then implement (one agent per unit, then tests, gates and a review). On Claude Code, workflow-factory runs the same documents unattended and ends in a pull request." width="100%"></p>

**More documentation:** the [Workflow](plugins/workflow/README.md) has the quick start, the modes, the supported stacks and the usage of each skill. The [Factory](plugins/workflow/factory/README.md) has the flow of a run, the gates, the commands, the monorepo support, the resolution of skills and the dashboard.

#### Example

**Interactive example.** Run the commands in order. Each one tells you the next command and waits for your approval.

```
/workflow-explore-idea  Let users export their orders as CSV   # asks questions, saves prd.md
/workflow-specify       2026-10-27-export-orders                # analyzes the code, writes spec.md
/workflow-plan          2026-10-27-export-orders                # breaks the spec into stories, writes plan.md
/workflow-implement     2026-10-27-export-orders                # one agent per unit, with tests, review and verification
```

For a small fix, use `/workflow-quick-fix  The CSV export drops the last row`. To start from a Jira issue, a file or pasted text, give it to the first command.

**Autonomous example.** The factory starts from the latest document in the feature folder. With a PRD it writes the spec, the plan and the code. With a spec it writes the plan and the code. With a plan it writes the code. Write what you want with the skills above (you can stop after any step), then hand the folder to the factory:

```
/workflow-factory  2026-10-27-export-orders   # runs in the background and relays questions and gates in the chat
```

At each gate you review the document and approve it, and the run goes on. By default the factory stops for the spec, the plan, the final verification and the pull request. At the end it reports the pull request. It needs [uv](https://docs.astral.sh/uv/), `git`, the GitHub CLI (`gh`, logged in) and, by default, a repository with at least one commit (without one, the factory runs with `--no-commit` and says so).

You can also drive it from a terminal and follow every run in a local dashboard:

```bash
./install_factory.sh                    # once: puts wfactory and wfc on the PATH
wfactory init .specs/features/2026-10-27-export-orders
wfactory run  .specs/features/2026-10-27-export-orders
wfactory dashboard --open               # board of every run: live traces, docs, answer, approve
```

#### Factory Conductor

**One terminal for everything.** `wfc` opens a tmux session with the `factory-conductor` agent. Say what you want ("explore this idea in `~/projects/shop`", "run the export feature", "where did we stop?"). It runs the discovery interview in a pane where you answer, then starts the factory and relays the questions and gates, for one or several projects. It never approves for you. It needs `tmux` and `claude`.

Documents are saved in `.specs/features/<date>-<name>/`. Monorepos are supported: each unit of the plan names its project, and the tests and checks run per project.

---

## Recommendations

Third-party plugins that complement this repository. Each one documents its own usage in its repository.

- **[Elephant-Goldfish Model (EGM)](https://github.com/google/elephant-goldfish-model)** (Google): helps with system design and reviews what already exists. You design with an assistant that holds the context, and fresh reviewer subagents challenge the draft. Pairs well with the [`architecture`](#architecture--system-design-c4--adrs) plugin and with `/workflow-specify`.

  ```sh
  claude plugin marketplace add google/elephant-goldfish-model
  claude plugin install egm@egm
  ```

- **[Archify](https://github.com/tt-a1i/archify)** (Apache-2.0): turns an idea, a plan or a codebase into interactive HTML diagrams (architecture, sequence, ERD and more). Use it to visualize the current architecture before `/workflow-specify`.

  ```sh
  npx -y skills@latest add https://archify.si --skill archify --agent claude-code --global --copy --yes
  ```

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
