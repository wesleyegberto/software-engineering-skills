# Shared skill scripts — maintenance guide

Bash scripts that skills run for steps that have exactly one right answer: session bookkeeping, the quality gates and the feature worktree. Moving those steps out of the prompt makes them cheaper (no tokens spent working out JSON, timestamps, slugs or which commands to run) and consistent (the same input always gives the same result).

The rule of thumb for what belongs here: **if a step can be written down as an algorithm with no judgment call, it is a script; if it needs judgment (interviews, design, review, deciding what to fix), it stays in the skill.**

## Layout and distribution

```
scripts/
├── shared/                  ← canonical sources (edit only here)
│   ├── README.md            ← this file
│   ├── feature-session.sh
│   ├── verify.sh
│   ├── worktree.sh
│   └── references/
│       └── workflow-inputs.md   ← not a script: a reference the feature-development skills read
└── sync-shared.sh           ← copies shared/ into the skills that use them
```

Each plugin is installed on its own, into a versioned cache folder (`~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/`). A skill therefore **cannot** reach a script in another plugin, or in the repository root, by a relative path. Every skill that uses a script ships its own copy in `<skill>/scripts/`, and the skill resolves it from its own base directory.

| Script | Copied into |
|--------|-------------|
| `feature-session.sh` | `java-feature-development`, `node-feature-development`, `python-feature-development`, `react-feature-development`, `nextjs-feature-development` |
| `verify.sh` | the five skills above, `java-spring-boot-verification-loop`, `workflow-implement` |
| `worktree.sh` | `workflow-implement` |
| `wfcore/*.py` | `workflow-implement` (into `scripts/wfcore/`) and the factory package (`workflow_factory/wfcore/`) |
| `references/workflow-inputs.md` | the five skills above that have `feature-session.sh`, and `programming-skills:feature-development`; it lands in their `references/` folder |

`workflow-inputs.md` is the shared "find the inputs before you interview" step: it asks the user whether documentation exists (any format), looks for the feature's workflow documents in `.specs/features/`, says what to do with a plan, a spec or a PRD, and allows suggesting a workflow skill only when it is installed. A skill that uses it cites it from its pre-flight; it skips it in workflow mode.

`wfcore/` is the one Python entry here: a standard-library-only package (stack detection, `plan.md` parsing and ordering, scenario ids and the coverage checks, the text pieces of a unit prompt). The `workflow-implement` scripts `plan_units.py`, `extract_unit.py` and `detect_stack.py` run it with plain `python3`, so the skill needs neither `uv` nor the factory; the factory imports its own copy, so the logic has one source. Keep it free of third-party imports: `factory/tests/test_skill_scripts.py` fails when a script pulls in `workflow_factory` or `pydantic`.

The list lives in the `targets()` function of `sync-shared.sh`. That function is the only place to change when a skill starts or stops using a script.

### Workflow for any change

1. Edit the file in `scripts/shared/`, never a copy.
2. `scripts/sync-shared.sh` copies it to every target.
3. `scripts/sync-shared.sh --check` exits 1 when a copy differs from its source. Run it before committing; it is also in the README's contribution checklist.
4. If you change a command, flag or output line, update the skills that call it (see [Consumers](#consumers)).

## Conventions for every script

- **Bash 3.2 compatible.** macOS ships `/bin/bash` 3.2: no associative arrays, no `${var,,}`, no `mapfile`. Test with `/bin/bash script.sh`, not just `bash`.
- **No required dependencies** beyond POSIX tools (`sed`, `awk`, `grep`, `date`, `mktemp`). Optional tools (`python3`, `node`, `jq`) are used only behind a `command -v` check, with a fallback.
- **BSD and GNU compatible.** BSD `sed` has no `\t`, `\x1b` or `-i` without an argument. Build such characters with `$'\t'` and keep in-place edits out of the scripts.
- **`shellcheck -S warning` clean.** Intentional word splitting is disabled file-wide with a `# shellcheck disable=` line right after the shebang.
- **Usage in the header.** The comment block at the top is also the `--help` / no-argument output (`sed -n '2,Np' "$0"`). Keep the line range in sync when the header grows.
- **Documented exit codes.** Skills branch on them, so they are part of the interface.
- **English only** (project rule), in code, comments and output.

---

## `feature-session.sh`

Session state of the `*-feature-development` orchestrators. It is the **only writer** of `.<stack>-dev/state.json`; the skills never create or edit that file by hand.

### Commands

```
feature-session.sh <stack> [--root DIR] <command> [args]
feature-session.sh slug "<text>"
```

| Command | Effect | Output / exit |
|---------|--------|---------------|
| `status` | Reads the session | `status=none\|in_progress\|paused\|complete dir=… step=… phase=… fix_rounds=n/2 completed=[…] slug=… date=…`, then `feature=<first line, 120 chars>` |
| `init "<feature>"` | Creates `.<stack>-dev/state.json`; fixes `slug` and `date` | exit 2 if a session already exists |
| `archive` | Moves everything in `.<stack>-dev/` (except `archive/`) to `.<stack>-dev/archive/<YYYYmmdd-HHMMSS>/` | exit 2 if the folder does not exist |
| `step <step> [<phase>]` | Sets `current_step` (and `current_phase`); numbers stay numbers, anything else (`checkpoint-2`) becomes a string | |
| `done <step>` | Appends to `completed_steps` (idempotent) | |
| `fix-round` | Increments `fix_rounds` | exit 3 when 2 rounds were already used (nothing changes) |
| `pause` / `resume` | `status` = `paused` / `in_progress` | |
| `finish [--dest DIR] [--only "a.md b.md"]` | `status=complete`, then moves the artifacts and removes `.<stack>-dev/` | prints `dest=<path>`, `moved: …`, `not moved: …` |
| `slug "<text>"` | Prints the slug of a text | |

Stacks: `java`, `node`, `python`, `react`, `nextjs`. Exit codes: `0` ok · `1` usage error · `2` the session state does not allow the command · `3` fix-round limit reached.

### `finish` modes

- **Standalone** (no `--only`): moves `*.md` and `state.json` to `--dest`, or by default to `.specs/features/<date>-<slug>/artifacts/<stack>/`. A file already present at the destination is never overwritten; it is reported under `not moved`. `.<stack>-dev/` is removed only when empty (an `archive/` folder keeps it).
- **Workflow mode** (`--only`): moves only the listed files, then deletes `.<stack>-dev/` with everything else in it. The other phase files are working copies that the `workflow-implement` orchestrator does not read.

### `state.json` format

```json
{
  "feature": "<full $ARGUMENTS, JSON-escaped>",
  "slug": "exportacao-de-pedidos",
  "date": "2026-12-07",
  "status": "in_progress",
  "current_step": "checkpoint-2",
  "current_phase": 4,
  "completed_steps": [1, 2, 3],
  "fix_rounds": 0,
  "started_at": "2026-12-07T21:30:07Z",
  "last_updated": "2026-12-07T21:45:12Z"
}
```

The reader (`get()`) is a line-based `sed` that understands **only this exact layout**: two-space indent, one key per line, the array on one line. That is safe because the script is the only writer. If you add a field, add it to `write_state()`, `load()` and `save()` together, and keep it on one line.

### Slug rules

The first non-empty line of the feature text, transliterated to ASCII (`python3` NFKD when available, otherwise a `sed y///` table of common Latin accents), lowercased, every run of non-alphanumerics replaced by `-`, and trimmed. It is capped at 60 characters, cut back to the last hyphen. An empty result becomes `feature`. The slug and date are fixed at `init`, so a session that spans midnight keeps one artifact folder.

---

## `verify.sh`

Runs the quality gates of a project and records their **real** results. Every row comes from a command that ran. Test counts and coverage are read from report files, never inferred from the log.

### Usage

```
verify.sh [--stack STACK]... [--project PATH[:STACK]]... [--root DIR] [--out FILE]
          [--log-dir DIR] [--skip gate,gate] [--security]
```

`STACK` is `java`, `node`, `react`, `nextjs`, `angular`, `python`, `ruby`, `php`, `go`, `rust` or `dotnet`.

- Without `--stack` or `--project`, it verifies every detected stack (a fullstack project gets all of them). When the root has no build file of its own, or only groups workspaces, it looks for projects below it instead (see "Monorepo").
- `--project PATH[:STACK]` (repeatable) verifies a project folder of a monorepo: the gates run from that folder, with the stack detected there or given after the colon (`apps/api:java`), and every row of the report names it (`java (apps/api)`). A unit that touches several projects passes each one.
- `--out` writes the Markdown report to a file as well as stdout.
- `--log-dir` sets where the full log of each gate goes. The default is a new temp dir, kept out of the repository so the session folder can still be removed by `finish`.
- `--skip` takes gate names: `build`, `typecheck`, `static`, `lint`, `format`, `test`, `security`.
- `--security` forces OWASP Dependency-Check on Java. It is slow: it downloads the NVD database on first use.

Exit codes: `0` no blocking gate failed · `1` a blocking gate failed · `2` usage error or no stack detected.

### Result values

| Result | Meaning | Blocks? |
|--------|---------|---------|
| `PASS` | exit 0 | — |
| `FAIL` | non-zero exit of a blocker gate; the last 40 log lines go to the report | yes |
| `FINDINGS` | non-zero exit of an informational gate (security) | no |
| `NOT CONFIGURED` | the project does not set the tool up; the gate did not run | no |
| `NOT INSTALLED` | the project configures the tool, but the command was not found (exit 127) | no; the skill should say so |
| `SKIPPED` | listed in `--skip` | no |

Blocker gates: `build`, `typecheck`, `static`, `lint`, `format`, `test`. Informational: `security`. Coverage is always informational and is never a gate.

### Stack detection

Detection mirrors `workflow-implement` Step 1 and the factory's `stacks.py`. Keep all three in sync.

| Signal | Stack |
|--------|-------|
| `pom.xml` or `build.gradle*` | `java` |
| `package.json` + `nest-cli.json` | `node` |
| `package.json` + `next.config.*` | `nextjs` |
| `package.json` + `src/App.tsx` / `src/App.jsx` | `react` |
| other `package.json` | `node` |
| `pyproject.toml`, `Pipfile` or `requirements.txt` | `python` |
| `package.json` + `angular.json` (checked before NestJS and Next.js) | `angular` (gates as `node`) |
| `Gemfile` | `ruby` |
| `composer.json` | `php` |
| `go.mod` | `go` |
| `Cargo.toml` (not a `[workspace]` without `[package]`) | `rust` |
| `*.csproj`, `*.fsproj`, `*.sln`, `*.slnx` | `dotnet` |

A `package.json` with `workspaces` (or next to `pnpm-workspace.yaml`, `turbo.json`, `nx.json`, `lerna.json`) and a `pyproject.toml` with `[tool.uv.workspace]` only group packages: they are not a `node` or `python` project.

### Monorepo

If the root has none of the signals above, `verify.sh` walks the folders below it (3 levels, skipping `node_modules`, `target`, `build`, `dist`, `out`, `vendor`, `coverage`, venvs and hidden folders) and verifies each project it finds; a project nested inside another of the same family (a Maven module, a package of a Node project) belongs to it. A root that has its own build file is verified alone, as before: pass `--project` to add the others. Paths with spaces are not supported.
### Gates per stack

**Go.** `go build ./...`, `go vet ./...` (static), `golangci-lint run` if installed and configured, `go test ./...`, `govulncheck ./...` if installed (informational). **Rust.** `cargo build --all-targets`, `cargo fmt --check` and `cargo clippy -D warnings` if installed, `cargo test`, `cargo audit` if installed. **.NET.** `dotnet build`, `dotnet test --no-build`, `dotnet list package --vulnerable`. **Ruby.** `bundle exec rubocop` with `.rubocop.yml`; `rspec` (or `rake test`); `bundler-audit` if installed. **PHP.** `phpstan` and `phpcs` when configured; `composer test` or `phpunit`; `composer audit`. Each is `NOT CONFIGURED` or `NOT INSTALLED` when the project or the machine lacks the tool.

**Java.** The runner is `./mvnw` if it is executable, else `mvn`, with `-B -ntp`. For Gradle: `./gradlew`, else `gradle`, with `--console=plain`.

| Gate | Maven | Gradle | Configured when |
|------|-------|--------|-----------------|
| build | `-DskipTests clean verify` | `assemble` | always |
| static | `-DskipTests compile` + `spotbugs:check` / `pmd:check` / `checkstyle:check` | `checkstyleMain` / `pmdMain` / `spotbugsMain` | the plugin appears in a root or first-level `pom.xml` / `build.gradle*` |
| test | `test`, then `jacoco:report` (keeps the test exit code) | `test`, then `jacocoTestReport -x test` | always; the coverage step only when JaCoCo is declared |
| security | `org.owasp:dependency-check-maven:check` | `dependencyCheckAnalyze` | the plugin is declared, or `--security` |

Reports: `target/surefire-reports/TEST-*.xml` and `build/test-results/test/*.xml` (also one module level deep); `target/site/jacoco/jacoco.csv` and `build/reports/jacoco/test/jacocoTestReport.csv`.

**Node / React / Next.js.** The package manager comes from the lockfile (`pnpm-lock.yaml`, `yarn.lock`, `bun.lock[b]`, else `npm`). Script names are read with `node -e`, falling back to `jq`. Every gate runs with `CI=true`, which also keeps Vitest out of watch mode.

| Gate | Command | Configured when |
|------|---------|-----------------|
| typecheck | `typecheck` or `type-check` script, else `node_modules/.bin/tsc --noEmit` | a script exists, or `tsconfig.json` plus a local TypeScript |
| lint | `lint` script | script exists |
| build | `build` script (`next build` in Next.js) | script exists |
| test | `test` script | script exists and is not npm's `no test specified` placeholder |
| security | `npm audit --omit=dev` / `pnpm audit --prod` / `yarn npm audit` (fallback `yarn audit`) | always, except bun |

Test counts come from a fresh `junit.xml`, `reports/junit*.xml` or `test-results/*.xml` when present. Otherwise they come from the output: the Jest `Tests:` line, the Vitest `Tests` line, or the node:test TAP `# tests/# pass/# fail` lines. Coverage comes from `coverage/coverage-summary.json` (`lines.pct`).

**Python.** Every command is prefixed with `uv run` (when `uv.lock` exists and `uv` is installed), `poetry run` (`poetry.lock`) or `pipenv run` (`Pipfile.lock`). "Configured" means the tool is mentioned in `pyproject.toml`, `setup.cfg`, `tox.ini`, `requirements*.txt` or `Pipfile`, or that its own config file exists.

| Gate | Command | Configured when |
|------|---------|-----------------|
| lint / format | `ruff check .` / `ruff format --check .` | `[tool.ruff]`, `ruff` in dependencies, or `ruff.toml` |
| typecheck | `mypy` (or `mypy .` when no `files =` is set), else `pyright` | `[tool.mypy]` / `mypy.ini`, or `[tool.pyright]` / `pyrightconfig.json` |
| test | `pytest -q --junitxml=<logdir>/pytest-junit.xml` (+ `--cov --cov-report=json:<logdir>/coverage.json`) | `pytest` mentioned, or `pytest.ini` / `conftest.py`; `--cov` only when `pytest-cov` is mentioned |
| security | `pip-audit`, else `bandit -q -r .` (excluding `.venv`, `tests`, `node_modules`) | mentioned in the config, or `pip-audit` on `PATH` |

### Freshness of reports

Only report files newer than the run's start marker (`<logdir>/.start`) are parsed, so stale reports from an earlier build never show up as this run's counts.

### Extending

- **New gate in an existing stack:** add a `run_gate <stack> <gate> blocker|info <details-fn|-> "<command>"` call (or `not_configured` when the tool is absent) inside `verify_<stack>()`. Add the gate name to the `--skip` list in the header and to the table above.
- **New report format:** add a parser next to `junit_counts` / `jacoco_line_coverage` / `json_pct` and call it from the stack's `*_test_details` function. Parsers get the gate log path as `$1` and print one short line.
- **New stack:** add it to `detect()`, write a `verify_<stack>()` function, and add a case to the dispatch loop. Then add it to `stacks.py`, to the `workflow-implement` Step 1 table and to `feature-session.sh`'s stack list.

---

## `worktree.sh`

Git worktree of a feature for `workflow-implement --worktree`. It replaces a host tool that switches the session's directory: the script only creates and finishes the worktree, and prints its path; the skill runs every later command there (`cd "<path>" && …`, `verify.sh` from that folder) and passes the path to its unit agents. The same flow works on every host.

### Commands

```
worktree.sh [--root DIR] [--tool-dir DIR] create --spec <spec folder>
worktree.sh [--root DIR] [--tool-dir DIR] status --spec <spec folder>
worktree.sh [--root DIR] [--tool-dir DIR] finish merge|pr|keep --spec <spec folder> [-m "<commit message>"]
```

`--tool-dir` is the project folder of the AI tool running the skill, where the worktrees live: `.claude` (Claude Code), `.codex` (Codex), `.cursor` (Cursor), `.gemini`, `.agents`, ... It must be a single folder name relative to the root. Default: `$WORKFLOW_TOOL_DIR`, else `.claude` inside Claude Code (`CLAUDECODE` is set), else `.agents`. Pass the same value to every command of a feature: `status` and `finish` find the worktree through it.

| Command | Effect | Output / exit |
|---------|--------|---------------|
| `create` | Branch `feature/<folder name>` from the current HEAD, worktree at `<root>/<tool dir>/worktrees/feature-<folder name>`. Adds `/<tool dir>/worktrees/` to `.git/info/exclude` when it is not ignored. Copies the spec folder into the worktree when it is untracked or modified in the main checkout. Records the base branch in `git config branch.<branch>.workflowbase`. Reuses a registered worktree (resume) without copying again | `path=`, `branch=`, `base=`, `spec_copied=yes\|no`, `resumed=yes\|no`; exit 2 without commits or when the path exists but is not a worktree |
| `status` | Reads the fields | `path=`, `branch=`, `base=`, `exists=yes\|no` |
| `finish keep` | Commits every change in the worktree (`git add -A`, respects `.gitignore`) | `committed=yes\|no`, `commit=` |
| `finish merge` | Commits, checks that the main checkout is on the base branch and that the base is an ancestor of the branch, stashes the main checkout's uncommitted copy of the spec folder (kept, never dropped), fast-forwards, removes the worktree and deletes the branch | `spec_stash=` when it stashed, `merged_into=`, `removed=yes`; exit 2 when the main checkout is on another branch, 3 when a fast-forward is not possible (nothing changed besides the commit) |
| `finish pr` | Commits, pushes the branch, runs `gh pr create --base <base>` with `<spec>/implementation-status.md` as the body (the last commit subject as the title) | `pr_url=`; exit 4 when `gh` is missing or push/PR fails |

`-m` is required by `finish` only when the worktree has changes. Exit codes: `0` ok · `1` usage error · `2` the repository state does not allow the command · `3` fast-forward not possible · `4` a git/gh command failed.

### Testing

In a throwaway repository, with `/bin/bash`: `create` with an untracked spec folder (`spec_copied=yes`, the main `git status` does not list `<tool dir>/`; repeat with `--tool-dir .codex`), `create` again (`resumed=yes`), `finish keep` without `-m` on a dirty worktree (exit 1), `finish merge` from another branch (exit 2), after a diverging commit on the base (exit 3), and the normal merge (stash listed, worktree and branch gone). `finish pr` needs a GitHub remote and `gh`.

---

## Consumers

Search with `grep -rn '\$SESSION\|\$VERIFY\|verify\.sh\|feature-session\.sh\|worktree\.sh' plugins --include=*.md`.

| Skill | Uses |
|-------|------|
| `*-feature-development` (5) | `## Scripts` section defines `$SESSION` and `$VERIFY`; Pre-flight (`status`, `resume`, `archive`, `init`); step bookkeeping (`done`, `step`); checkpoints (`pause`); fix loop (`fix-round`, exit 3); verification step (`$VERIFY --stack <stack> --out .<stack>-dev/verification.md`); Completion (`finish`); workflow mode (`step <impl step>`, `finish --dest … --only "implementation.md quality.md"`) |
| `java-spring-boot-verification-loop` | Phases 1–4 through `verify.sh --stack java` |
| `workflow-implement` | Step 5 and `references/quality.md` ("Feature-level gates"): `verify.sh --out <feature folder>/verification.md`; Step 0.5 and the final report, through `references/worktree.md`: `worktree.sh create` / `finish` |

Implementation step per skill (used in workflow mode): Java, Node and Python use `4`; React and Next.js use `3`.

## Testing a change

There is no automated suite yet. Before syncing:

```sh
shellcheck -S warning scripts/shared/*.sh
/bin/bash -n scripts/shared/*.sh
```

Then exercise the changed paths in a throwaway directory, with `/bin/bash` (3.2):

- **`feature-session.sh`:** `init` with a multi-line text containing quotes, a tab and accents (then `python3 -m json.tool .<stack>-dev/state.json`); a second `init` (exit 2); `step checkpoint-2 4`; `done` twice with the same step; `fix-round` three times (the third exits 3); `pause`/`resume`; `finish` with and without `--only`; `archive`.
- **`verify.sh`:** a minimal project per touched stack with one passing and one failing test, so the counts read `1 passed, 1 failed, … 2 total` and the coverage is present.
  - Python: `uv` + `pytest-cov` + `ruff`.
  - Node: a `test` script with `node --test --test-reporter=tap`.
  - Maven: JUnit + JaCoCo, with an explicit `maven-compiler-plugin` version (the default 3.1 rejects modern Java).
  - Check `--skip`, `--out` and the exit code.

## Known limitations

- Node test counts without a JUnit reporter depend on the runner's summary line; unknown runners report "counts not found in the output (see log)".
- Static analysis and Dependency-Check detection is a text match on the build files (root and one module level). A plugin applied from a parent POM or a convention plugin is missed; run that gate by hand.
- A Python tool installed only globally, while the project runs through `uv run`, shows up as `NOT INSTALLED`.
- Not covered, so the calling skill does them itself: the secrets scan and the diff review (`java-spring-boot-verification-loop` Phases 4 and 6), E2E suites, and custom project gates (Makefile targets, `check` scripts).
- `bun` has no audit command, so its security gate is `NOT CONFIGURED`.
