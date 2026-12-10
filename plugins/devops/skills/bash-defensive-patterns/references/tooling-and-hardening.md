# Bash tooling, version features and hardening

## Version-gated features

| Version | Useful features |
|---------|-----------------|
| 4.3 | `wait -n`, nameref (`declare -n ref=var`) |
| 4.4 | `${v@Q}` shell-quote, `${v@E}`, `${v@P}`, `${v@A}`, `mapfile -d`, `inherit_errexit` |
| 5.0 | `${v@U}`, `${v@L}`, `EPOCHREALTIME`, `BASH_ARGV0` |
| 5.1 | more `@` transformations, `compat` options |
| 5.2 | `varredir_close`, better `exec` errors |

macOS ships bash 3.2: no associative arrays, `mapfile`, `${v,,}`. Either require Homebrew bash or target POSIX sh (`references/posix-sh.md`).

## Tools

- ShellCheck (`enable=all`, `external-sources=true`), shfmt (`-i 2 -ci -bn -sr -kp`), checkbashisms.
- Testing: bats-core (default), shellspec (BDD, mocking), shunit2.
- Docs: shdoc (markdown from comments), shellman (man pages). CLI scaffolding: bashly.
- Dependency handling: vendor and pin scripts you source; verify checksums of downloaded scripts.
- CI: pre-commit with shellcheck + shfmt + checkbashisms; matrix on bash 4.4/5.x (official `bash:5.2` image) and macOS; `actionlint` for workflows that embed shell.

## Hardening

- Secrets: never in argv (visible in `ps`) or `set -x` output; read from stdin/env/files with `umask 077`; `gitleaks` in CI.
- Validate all external input against an allowlist (`[[ $n =~ ^[0-9]+$ ]]`); no `eval`; arrays for dynamic commands.
- Verify checksums/signatures of anything downloaded and executed; avoid `curl | sh` for your own tooling.
- Audit unnecessary `sudo`; run untrusted scripts in a container with dropped privileges.
- Structured logs for aggregation: JSON via `jq -n --arg k "$v" '{k:$k}'`, `logger -t "$SCRIPT_NAME" -p user.info` for syslog, trace ID passed to child scripts.
- Debugging: `--trace` flag enabling `set -x` (with `PS4='+ ${BASH_SOURCE}:${LINENO}: '`), `trap ... ERR` with `$LINENO`, `bash -x`.
