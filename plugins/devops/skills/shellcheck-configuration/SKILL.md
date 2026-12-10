---
name: shellcheck-configuration
description: Configure and run ShellCheck static analysis for shell scripts - .shellcheckrc, target shell selection, optional checks, inline suppressions, SC code fixes, pre-commit and CI integration, output formats. Use when setting up shell linting, fixing or triaging ShellCheck warnings, deciding which warnings to suppress, or checking scripts for POSIX portability.
metadata:
  scope: infrastructure
  version: "2.0.0"
---

# ShellCheck Configuration

## Setup decision

1. Pick the dialect per script, not per repo guess: `# shellcheck shell=sh` (or the shebang) for POSIX scripts, `shell=bash` for bash. Analysing a POSIX script as bash hides portability bugs (SC3xxx codes appear only with `shell=sh`/`dash`).
2. Project `.shellcheckrc` (picked up from the script's directory upwards):

```
shell=bash
external-sources=true
enable=require-variable-braces,check-unassigned-uppercase,avoid-nullary-conditions
# SC1091: sourced files not followed in CI (document every disable on its own comment line)
disable=SC1091
```

3. Run `shellcheck --severity=warning` in CI (fail on warning and above); tighten to `style` once the backlog is clean. `shellcheck --list-optional` shows opt-in checks.

## Triage rules

- Fix, do not disable. Never disable globally the quoting and safety codes: SC2086 (unquoted expansion), SC2046, SC2068, SC2155 (declare and assign separately so `$?` is not masked), SC2164 (`cd` without `|| exit`).
- Suppress only with an inline directive on the line, with a reason: `# shellcheck disable=SC2034 # exported for the sourcing script`. A file-wide directive belongs right after the shebang.
- `source`d files: add `# shellcheck source=./lib.sh` (or `source-path=SCRIPTDIR` plus `-x`), otherwise SC1090/SC1091 fire.
- SC2015 (`A && B || C`) is a real bug when B can fail: use `if`.
- SC2181 and SC2012 are style/portability, usually fix by testing the command directly and using `find`.
- When ShellCheck cannot see a variable used by another file or by `eval`, prefer `export` or a comment-marked suppression over `_` renames.

## Integration order

pre-commit (`shellcheck-py` or `koalaman/shellcheck-precommit`) -> CI job over `git ls-files '*.sh'` plus extensionless files with a shell shebang -> editor plugin. Use `-f gcc` for annotations, `-f json1` for tooling, `-f checkstyle` for report parsers, `-f diff` to auto-apply fixes (`shellcheck -f diff f.sh | patch -p1`).

## Which reference to load

| Need | Reference |
|------|-----------|
| Meaning and fix for SC1xxx/SC2xxx/SC3xxx codes, common violation rewrites | `references/error-codes-and-fixes.md` |
| Pre-commit, GitHub Actions, GitLab CI snippets, config presets (strict POSIX vs relaxed bash), checking many files, caching, output formats | `references/integration-and-ci.md` |
