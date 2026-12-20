# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project follows [Semantic Versioning](https://semver.org/).

## [2.0.0] - 2026-12-20

Major release. The feature workflow is now a pipeline of separate steps with its own runner (the workflow factory), the plugins work on more hosts, and the agent and skill catalog is consolidated. Several agents, skills, commands and installers were removed or renamed, so update your setup before you upgrade (see **Breaking changes**).

### Breaking changes

- Feature-development agents are replaced by one agent per stack: `java-developer`, `node-developer`, `python-developer`, `frontend-developer` and `mobile-developer`. The old `*-feature-development`, `java-spring-boot`, `javascript-developer`, `typescript-developer`, `react-developer`, `nextjs-developer`, `angular-developer` and `ios-developer` agents are removed.
- Architecture agents are consolidated. `architect-plan`, `event-sourcing-architect`, `graphql-architect`, `hybrid-cloud-architect` and `system-architecture-reviewer` are removed. `architecture-plan`, `architect-review`, `cloud-architect-planner` and an expanded `backend-architect` replace them.
- DevOps shell and Kubernetes agents are merged. `bash-expert` and `posix-shell-developer` become `shell-expert`, and `kubernetes-expert` is removed.
- Documentation agents are removed (`api-documenter`, `documentation-architect`, `mermaid-expert`, `reference-builder`, `tutorial-builder`). The `technical-writing` skill and the `doc-review` command replace them.
- The `error-detective` agent is removed.
- The test generation commands are renamed: `test-generate-unit-tests` becomes `test-generate-unit` and `test-generate-e2e-tests` becomes `test-generate-e2e`. `code-review-best-practices` is removed, and the Python `code-review` command becomes the `python-code-review` skill.
- Many skills are removed because the model already knows the content or another skill absorbed it. They include `java-architect`, `java-jpa-patterns`, `fullstack-guardian`, `javascript-coding-standards`, `javascript-modern-patterns`, `node-tests`, `angular-architect`, `angular-new-app`, `react-patterns`, `react-state-management`, `nextjs-app-router-patterns`, `react-native-architecture`, `frontend-top-design`, `multi-cloud-architecture`, `code-patterns`, `debugging-strategies`, `error-handling-patterns`, `git-advanced-workflows` and `programming`. `blast-radius` is merged into `breaking-change-detector`.
- The `workflow-create-prd` skill is removed. `workflow-explore-idea` replaces it.
- Gemini support is removed: `install_gemini.sh`, the `gemini-extension.json` manifests, the `.toml` command files and `GEMINI.md` as an instruction file (use `AGENTS.md`). Antigravity reads `plugin.json` and converts the `.md` commands to skills when it installs a plugin.

### Added

#### Workflow plugin

- The feature flow is split into steps: idea → PRD → spec → plan → implementation → verification.
- New skills: `workflow-explore-idea` (PRD), `workflow-specify` (spec), `workflow-plan` (plan), `workflow-verify` (independent verification per unit and per feature), `workflow-intake` and `workflow-quick-fix`.
- Acceptance criteria are written as Given/When/Then scenarios, tagged by test level (`SC-n`).
- `workflow-implement` runs through deterministic stdlib scripts and checks each unit with `unit_check.py`. It supports the `--worktree` and `--monitor` flags.
- `workflow-verify` fans out into review lenses for large features and numbers its findings (F1, F2, ...).
- `workflow-setup` sets up stacks, agents and the factory, not only folders.
- New commands `/recall` and `/catch-up`, and the `factory-conductor` agent for discovery and factory from one terminal.

#### Workflow factory

- New Python package `workflow_factory`: engine, board, HTML dashboard, dynamic worker pool, worktree and in-place modes, heartbeat and inbox.
- Agent-CLI neutral design, with monorepo resolution. It runs only on Claude Code for now.
- `commit_undeclared` policy, per-unit phase tracking, severity tags on the dashboard and `--wait-on-limit`.
- Installer: `install_factory.sh`.
- Dashboard: `wfc dashboard` (or `wfc --dashboard`) opens it in its own tmux tab. It shows the board, the documents in a modal or side by side with line comments, and a full-screen trace.
- Discovery: `wfc idea` registers a `factory.json` with `discovery: true`, so a feature shows on the board while its PRD is written.
- Isolation: units run in one git worktree each by default. `--no-worktree` (alias `--in-place`) runs them in the current branch and commits each one on the feature branch. `--no-commit` leaves everything uncommitted, and `--git-init` creates a repository. Without git or a first commit, the factory runs as `--no-commit` and warns.

#### Hosts and installation

- Plugin manifests for Cursor, Codex and Antigravity (`plugin.json` with `version`), plus `.agents` and `.cursor-plugin` marketplaces.
- Installers `install_codex.sh` and `install_cursor.sh`. The `architecture` plugin is registered in the installers.
- Skills and agents use host-neutral wording, so they work on Claude Code, Cursor, Codex and Antigravity.
- Agents pin official model IDs instead of aliases, and the validator checks them.

#### Skills, agents and commands

- `programming-skills`: skills `coding-discipline`, `build-the-lever`, `encode-lessons-in-structure`, `performance-measurement`, `fan-out-patterns`, `project-verification`, `planning-phase`, `parallel-feature-development`, a generic `feature-development` and a script-first `terminal-monitor`. Also the `comment-auditor` agent and the `/restate` command.
- `java`: `java-verification-suite` (Surefire and Failsafe setup, test gap audit), `java-test-log` and `java-tools`. `verify.sh` has a secrets scan gate.
- `frontend`: `mobile-development` skill.
- `docs`: `technical-writing` skill and `doc-review` command.
- Feature-development skills for Java, Node, Python, React and Next.js have `feature-session.sh` and `verify.sh` scripts.
- A script that estimates the context weight of each skill.

### Changed

- Feature-development skills are split into `references` (checkpoints, delivery, team, prompts, templates) and load shared conventions per step to save context.
- Feature-development skills have a workflow mode that accepts pre-supplied context.
- Review commands are rewritten, and their criteria live in separate reference files.
- `code-explain` delegates to the `code-explorer` agent.
- Prompts use plain instructions instead of shouting rules. Skills never weaken a check to make it pass.
- The README is rewritten with a banner, badges, task and host tables, a before/after section, update steps and a lifecycle diagram. The workflow and factory READMEs are reorganized, with a docs page per skill.
- Node and Next.js docs are translated to English, and the project `CLAUDE.md` requires English.

### Fixed

- Frontmatter of `planning-phase`, `angular-expert` and `git-guardrails`.
- Stale references in the Java agents and in `microservices-patterns`.
- `workflow-implement` now stops spawned subagents after collecting results.
- The factory dashboard shows the verify gate before the PR gate.
- `--wait-on-limit` sleeps in 60-second slices to survive macOS suspend.

## [1.0.0] - 2026-03-22

First release: a marketplace of plugins with agents, commands and skills for software engineering.

- Plugins: `architecture`, `devops`, `docs`, `frontend`, `java`, `node`, `programming-skills` and `python`, with about 380 skills, 60 agents and 65 commands.
- A first `workflow` plugin with four skills for feature development.
- Installers for Claude Code and Antigravity.
- Commands also ship in `.toml` format for Gemini.

[2.0.0]: https://github.com/wesleyegberto/software-engineering-skills/compare/v1.0.0...v2.0.0
[1.0.0]: https://github.com/wesleyegberto/software-engineering-skills/releases/tag/v1.0.0
