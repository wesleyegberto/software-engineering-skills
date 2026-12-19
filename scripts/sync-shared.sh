#!/usr/bin/env bash
# sync-shared.sh — copy the canonical scripts in scripts/shared/ into the skills that use them,
# With --check, also lints the Claude Code tool hints (scripts/tool_hints.py).
#
# Plugins are installed separately (each into its own versioned cache folder), so a skill
# cannot reach a script in another plugin by a relative path. Each skill ships its own copy
# in <skill>/scripts/; this file is the single list of those copies.
#
# Usage:
#   scripts/sync-shared.sh          # copy (overwrite) every target
#   scripts/sync-shared.sh --check  # exit 1 if any copy differs from its source (for CI / pre-commit)

set -euo pipefail

REPO=$(cd "$(dirname "$0")/.." && pwd)
SHARED="$REPO/scripts/shared"

FEATURE_DEV_SKILLS="
plugins/java/skills/java-feature-development
plugins/node/skills/node-feature-development
plugins/python/skills/python-feature-development
plugins/frontend/skills/react-feature-development
plugins/frontend/skills/nextjs-feature-development
"

# "<script> <skill dir> [<destination under it>]" lines.
targets() {
  for skill in $FEATURE_DEV_SKILLS; do
    echo "feature-session.sh $skill"
    echo "verify.sh $skill"
  done
  echo "verify.sh plugins/java/skills/java-spring-boot-verification-loop"
  echo "verify.sh plugins/programming-skills/skills/feature-development"
  # references: the path under shared/ is also the path under the skill
  for skill in $FEATURE_DEV_SKILLS plugins/programming-skills/skills/feature-development; do
    echo "references/workflow-inputs.md $skill"
  done
  echo "verify.sh plugins/workflow/skills/workflow-implement"
  echo "worktree.sh plugins/workflow/skills/workflow-implement"
  # wfcore: standard-library package; the skill runs it with python3, the factory imports it.
  # Third column = destination under the target folder.
  for f in "$SHARED"/wfcore/*.py; do
    name=$(basename "$f")
    echo "wfcore/$name plugins/workflow/skills/workflow-implement scripts/wfcore/$name"
    echo "wfcore/$name plugins/workflow/factory/src/workflow_factory wfcore/$name"
  done
}

mode="${1:-sync}"
status=0
while read -r script skill destrel; do
  src="$SHARED/$script"
  case "$script" in */*) rel="$script" ;; *) rel="scripts/$script" ;; esac  # references/x.md stays where it is
  [ -n "${destrel:-}" ] && rel="$destrel"
  dest="$REPO/$skill/$rel"
  [ -f "$src" ] || { echo "missing source: $src" >&2; exit 2; }
  [ -d "$REPO/$skill" ] || { echo "missing skill: $skill" >&2; exit 2; }
  if [ "$mode" = "--check" ]; then
    if ! cmp -s "$src" "$dest"; then echo "out of date: $skill/$rel"; status=1; fi
  else
    mkdir -p "$(dirname "$dest")"
    cp "$src" "$dest"
    case "$dest" in *.sh) chmod +x "$dest" ;; esac
    echo "synced: $skill/$rel"
  fi
done < <(targets)

[ "$mode" = "--check" ] && [ $status -eq 0 ] && echo "all shared script copies are up to date"

# Claude Code tool names must use the canonical hint forms that tool_hints.py strips for the
# other hosts (Codex, Antigravity).
if [ "$mode" = "--check" ]; then
  python3 "$REPO/scripts/tool_hints.py" --check || status=1
fi
exit $status
