#!/usr/bin/env bash
# Installs the `wfactory` command (workflow factory) on the PATH with `uv tool`.
#
# The install is editable: changes to plugins/workflow/factory apply without reinstalling.
# Running this script again reinstalls it (e.g. after a dependency change).
# Uninstall with: uv tool uninstall workflow-factory
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FACTORY="$ROOT/plugins/workflow/factory"

if [ -t 1 ]; then GREEN=$'\033[32m' YELLOW=$'\033[33m' RED=$'\033[31m' RESET=$'\033[0m'
else GREEN='' YELLOW='' RED='' RESET=''; fi
ok()   { printf '  %s✓%s %s\n' "$GREEN" "$RESET" "$1"; }
warn() { printf '  %s!%s %s\n' "$YELLOW" "$RESET" "$1"; }
fail() { printf '  %s✗%s %s\n' "$RED" "$RESET" "$1" >&2; exit 1; }
has()  { command -v "$1" >/dev/null 2>&1; }

echo "Checking requirements"
[ -f "$FACTORY/pyproject.toml" ] || fail "factory not found at $FACTORY"
has uv || fail "uv not found; install it: https://docs.astral.sh/uv/getting-started/installation/"
ok "uv $(uv --version | awk '{print $2}') (it provides Python 3.11+ when the system has none)"
has git || fail "git not found"
ok "git $(git --version | awk '{print $3}')"
if has claude; then
  ok "claude $(claude --version 2>/dev/null | awk '{print $1}')"
else
  warn "claude not found: the factory runs its agents with Claude Code; install it and run \`claude\` once to log in"
fi
if has gh; then ok "gh $(gh --version | awk 'NR==1 {print $3}')"
else warn "gh not found: only needed to open pull requests (https://cli.github.com)"; fi

echo "Installing wfactory"
uv tool install --editable --reinstall --force "$FACTORY"

BIN="$(uv tool dir --bin)"
[ -x "$BIN/wfactory" ] || fail "wfactory was not installed in $BIN"
"$BIN/wfactory" --help >/dev/null || fail "$BIN/wfactory does not run"
ok "wfactory installed in $BIN"
if [ -x "$BIN/wfc" ] && "$BIN/wfc" --help >/dev/null 2>&1; then
  ok "wfc installed in $BIN (one terminal for discovery and the factory; needs tmux and claude)"
else
  warn "wfc was not installed: run this script again"
fi
has tmux || warn "tmux not found: only \`wfc\` needs it (the conductor and the discovery panes)"

case ":$PATH:" in
  *":$BIN:"*) ok "$BIN is on the PATH" ;;
  *) warn "$BIN is not on the PATH: run \`uv tool update-shell\` and open a new terminal" ;;
esac

cat <<EOF

Next steps, from a project root:
  wfactory init .specs/features/<folder>
  wfactory run .specs/features/<folder>
  wfactory dashboard --open

Or from any directory, in one terminal (needs tmux):
  wfc                      # starts the factory-conductor agent
EOF
