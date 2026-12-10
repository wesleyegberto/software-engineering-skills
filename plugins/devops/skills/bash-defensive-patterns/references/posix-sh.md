# POSIX sh (dash, BusyBox ash, `bash --posix`)

Use when the script must run on any Unix-like system: Alpine/BusyBox, Debian `/bin/sh` (dash), macOS minimal environments, init and installer scripts.

## Forbidden constructs and their replacements

| Bash-ism | POSIX replacement |
|----------|-------------------|
| arrays, `read -a` | positional parameters (`set -- a b c; for x; do ...; done`), newline-delimited strings with `while IFS= read -r`, or `IFS=: set -- $s` with IFS restored |
| associative arrays | files, `case`, or `awk` |
| `[[ ]]`, `=~`, `==` | `[ ]` with `=`, `case` for patterns |
| `local` | not in the standard (dash/ash/ksh accept it, but strict targets do not): prefix variable names per function, or run the body in a subshell `( ... )` |
| `set -o pipefail` | no replacement; capture with temp file or check each stage separately |
| `<(cmd)`, `>(cmd)` | temp file or `mkfifo` |
| `{1..10}`, `+=`, `${v//a/b}`, `${v:0:3}` | `seq`/`while` counter, `v="$v..."`, `sed`/`awk`, `cut`; `${v%suffix}`, `${v#prefix}`, `${v:-default}` are POSIX |
| `source file` | `. ./file` (use an explicit path) |
| `function f {` | `f() {` |
| `&>`, `\|&` | `>file 2>&1` |
| `$RANDOM`, `echo -e/-n`, `type`, `which` | `awk`/`/dev/urandom`, `printf`, `command -v` |
| `let`, `declare -i`, `((...))` | `$(( ... ))` |

Strict mode is `set -eu` only. Parse long options with a `while`/`case` loop (`getopts` handles short options only). Exit on failure explicitly: `cmd || exit 1`.

## Portable idioms

- Safe temp file: `tmp=$(mktemp) || exit 1; trap 'rm -f "$tmp"' EXIT INT TERM`
- Field parsing: `while IFS=: read -r user _ uid _; do ...; done < /etc/passwd`
- Command exists: `command -v cmd >/dev/null 2>&1 || { echo "cmd missing" >&2; exit 1; }`
- Missing utilities on minimal systems (`mktemp`, `seq`): provide a fallback function guarded by `command -v`.
- `trap - EXIT` after success if the trap reports an error.

## Test and lint targets

- Run under `dash` (primary), BusyBox `ash`, `yash` (strictest), `posh`; `bash --posix` is the weakest check.
- `sh -n script.sh` for syntax, `checkbashisms` for bashisms, `shellcheck --shell=sh` (SC3xxx codes are POSIX violations).

## Migrating bash to POSIX sh

1. Run `checkbashisms` and `shellcheck -s sh` to list violations.
2. Convert one function at a time: arrays first, then `[[`, `local`, process substitution, parameter expansion.
3. Run the existing Bats suite under `sh` after each step (`bash-testing-patterns`, compatibility section).
4. Keep a bash fallback only if a feature has no portable equivalent; document the limitation in the header.

## Constrained environments

BusyBox applets have fewer options than GNU tools (`sed -i`, `grep -P`, `find -printf`, `date -d` are missing or differ); `/tmp` may be read-only; no coreutils extensions; init scripts must be POSIX; Alpine's `/bin/sh` is ash, bash is absent unless installed.
