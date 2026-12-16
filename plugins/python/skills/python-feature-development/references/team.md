# Team announcement and panes

## Announcement

```
This skill will coordinate a team of specialist subagents to implement your feature:

  🔍 Code Explorer        — maps the existing codebase, patterns, and impact areas
  🏗️  Backend Architect    — designs the module structure, API, data model, and security
  🐍 Python Developer     — implements routes/views, services, repositories, and models
  🧪 Test Automator       — writes a focused suite: unit tests for pure logic, integration tests per flow (no mocks of internal collaborators)
  🔎 Code Reviewer        — reviews for correctness, security, performance, and consistency

Agents run in parallel where possible to save time. After tests and review, the build, lint, tests with coverage and dependency audit are run and recorded.
Each agent will open in a dedicated terminal pane (tmux or iTerm2) so you can follow progress in real time.

Shall I start the team and begin the feature development workflow?
1. Yes — let's go
2. No — I'll implement manually
```

## Pane parameters per step

| Step | `mode` | `label` | `pane-name` | `output-file` |
|------|--------|---------|------------|---------------|
| 2 – Code Explorer | `subagent` | `🔍 Code Explorer` | `🔍 explorer` | `.python-dev/codebase-analysis.md` |
| 3 – Backend Architect | `subagent` | `🏗️ Backend Architect` | `🏗️ architect` | `.python-dev/architecture.md` |
| 4 – Python Developer | `subagent` | `🐍 Python Developer` | `🐍 python` | `.python-dev/implementation.md` |
| 5a – Test Automator | `subagent` | `🧪 Test Automator` | `🧪 tests` | `.python-dev/tests.md` |
| 5b – Code Reviewer | `subagent` | `🔎 Code Reviewer` | `🔎 reviewer` | `.python-dev/review.md` |
