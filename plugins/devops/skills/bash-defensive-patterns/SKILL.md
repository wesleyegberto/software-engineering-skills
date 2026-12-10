---
name: bash-defensive-patterns
description: Defensive Bash and POSIX sh scripting for production-grade scripts - strict mode, traps, safe temp files, argument parsing, logging, idempotency, dry-run, GNU vs BSD portability, and POSIX sh restrictions and bashism migration. Use when writing or reviewing shell scripts, CI/CD pipeline scripts or system utilities, when a script must be portable (dash, ash, BusyBox, Alpine, macOS) or when converting bash to POSIX sh.
metadata:
  scope: infrastructure
  version: "2.0.0"
---

# Bash Defensive Patterns

Decide the dialect first, then apply the baseline. Testing is in `bash-testing-patterns`, linting in `shellcheck-configuration`.

## Choose the dialect

| Situation | Dialect | Shebang |
|-----------|---------|---------|
| Script runs only where you control bash (CI image, your servers) | bash 4.4+ | `#!/usr/bin/env bash` |
| Must run on macOS default bash 3.2, Alpine/BusyBox, minimal containers, init scripts, `curl \| sh` installers | POSIX sh | `#!/bin/sh` |
| Unsure | Start bash; if a portability requirement appears, load `references/posix-sh.md` | |

Document the minimum version in the header and check it at start when using bash 4.4+ features:
`(( BASH_VERSINFO[0] > 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] >= 4) )) || { echo "bash >= 4.4 required" >&2; exit 1; }`

## Baseline for every bash script

```bash
#!/usr/bin/env bash
set -Eeuo pipefail
shopt -s inherit_errexit 2>/dev/null || true   # bash 4.4+: errexit inside $(...)
IFS=$'\n\t'

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
tmpdir=$(mktemp -d)
trap 'rm -rf -- "$tmpdir"' EXIT
trap 'echo "error: line $LINENO: exit $?" >&2' ERR

: "${REQUIRED_VAR:?REQUIRED_VAR is not set}"
```

Rules that prevent most real incidents:

- Quote every expansion; arrays for lists (`"${items[@]}"`), never `for f in $(ls)`. NUL-safe file loops: `find ... -print0 | while IFS= read -r -d '' f`; `mapfile -t`/`readarray -d ''` to fill arrays.
- `set -e` is not a safety net: it is ignored in `if`/`&&`/`||` contexts and in command substitutions without `inherit_errexit`. Check critical commands explicitly.
- `printf` instead of `echo` for data; `command -v` instead of `which`; `$(...)` instead of backticks; `[[ ]]` in bash.
- Pass `--` before user-supplied paths (`rm -rf -- "$dir"`); never `eval` user input, build commands in arrays; `(umask 077; ...)` for secrets; `timeout 30 curl ...` for anything that can hang.
- Every function: `local` variables, validated arguments, documented return code; prefer returning data via stdout or `declare -g result`/nameref.
- Idempotent (check state before acting) and a `--dry-run` that prints instead of executing; destructive operations are guarded by an explicit variable check.
- Long options in scripts (`--verbose`), `--help`, documented exit codes, log to stderr, data to stdout.
- Portability: GNU vs BSD tools differ (`sed -i ''`, `date -d`, `readlink -f`, `xargs -r`); detect with `case "$(uname -s)"` and test on Linux and macOS.

## Which reference to load

| Need | Reference |
|------|-----------|
| Templates: safe script directory, function template, temp files, argument parsing, structured logging, signal handling / background jobs, atomic writes and safe cleanup, idempotent design, dry-run, named parameters, dependency checks | `references/patterns.md` |
| POSIX sh: forbidden constructs, replacements (arrays, `[[`, `local`, `pipefail`), test targets (dash, BusyBox ash, `bash --posix`), bash-to-sh migration, embedded/Alpine constraints | `references/posix-sh.md` |
| bash 5.x features by version, hardening (secrets, supply chain, sandboxing), tooling list (shfmt flags, checkbashisms, shdoc, bashly), CI matrix | `references/tooling-and-hardening.md` |

## Done checklist

- ShellCheck passes with minimal, commented suppressions (`shellcheck-configuration`); formatted with `shfmt -i 2 -ci -bn`.
- Bats tests cover the success path and each error path (`bash-testing-patterns`).
- Temp resources cleaned by an `EXIT` trap; no unquoted expansion; no `eval`.
- For POSIX targets: runs under `dash` and `sh -n`, `checkbashisms` clean.
