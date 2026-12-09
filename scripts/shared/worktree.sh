#!/usr/bin/env bash
# worktree.sh — git worktree of a workflow feature (workflow-implement --worktree).
#
# Canonical source: scripts/shared/worktree.sh (repository root).
# Copies live in each skill's scripts/ folder; refresh them with scripts/sync-shared.sh.
#
# The session never changes directory: `create` prints the worktree path, and the caller runs
# every later command there (cd "<path>" && ..., or --root "<path>") and passes the path to its
# subagents. Works the same on every host.
#
# Usage:
#   worktree.sh [--root DIR] [--tool-dir DIR] create --spec <spec folder>   # create (or reuse) the feature worktree
#   worktree.sh [--root DIR] [--tool-dir DIR] status --spec <spec folder>   # print the worktree fields, exists=yes|no
#   worktree.sh [--root DIR] [--tool-dir DIR] finish merge|pr|keep --spec <spec folder> [-m "<commit message>"]
#       merge  commit, fast-forward the branch the worktree came from, remove worktree and branch
#              (an uncommitted spec folder in the main checkout is stashed first, never dropped)
#       pr     commit, push the branch, open a PR (gh) with implementation-status.md as the body
#       keep   commit and leave branch and worktree for later
#
# <spec folder> is .specs/features/<date>-<slug> (relative to the root, or absolute).
# --tool-dir is the AI tool's project folder that holds the worktrees: .claude (Claude Code),
# .codex (Codex), .cursor (Cursor), .gemini, .agents, ... Default: $WORKFLOW_TOOL_DIR, else
# .claude inside Claude Code (CLAUDECODE is set), else .agents. Pass the same value to every
# command of a feature.
# Branch feature/<date>-<slug>, path <root>/<tool dir>/worktrees/feature-<date>-<slug>, created
# from the current HEAD. -m is required by finish when the worktree has changes to commit.
# Output: key=value lines (path, branch, base, spec_copied, exists, committed, pr_url, ...).
# Exit codes: 0 ok · 1 usage error · 2 repository state does not allow the command ·
#             3 fast-forward not possible (nothing removed) · 4 a git/gh command failed.

set -euo pipefail

ROOT=""
TOOL_DIR="${WORKFLOW_TOOL_DIR:-}"
SPEC=""
MESSAGE=""

die() { echo "error: $1" >&2; exit "${2:-1}"; }
usage() { sed -n '2,31p' "$0"; exit 1; }
git_root() { git -C "$ROOT" "$@"; }

resolve() {
  [ -n "$SPEC" ] || die "--spec is required"
  if [ -z "$ROOT" ]; then
    ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || die "not inside a git repository" 2
  fi
  ROOT=$(cd "$ROOT" && pwd -P)
  case "$SPEC" in
    "$ROOT"/*) SPEC=${SPEC#"$ROOT"/} ;;
    /*) die "--spec must be inside $ROOT" ;;
  esac
  SPEC=${SPEC%/}
  if [ -z "$TOOL_DIR" ]; then
    if [ -n "${CLAUDECODE:-}" ]; then TOOL_DIR=.claude; else TOOL_DIR=.agents; fi
  fi
  TOOL_DIR=${TOOL_DIR%/}
  case "$TOOL_DIR" in
    ""|/*|*/*|.|..) die "--tool-dir must be a single folder name relative to the root (e.g. .claude)" ;;
  esac
  NAME=$(basename "$SPEC")
  BRANCH="feature/$NAME"
  WT_DIR="$TOOL_DIR/worktrees"
  WT="$ROOT/$WT_DIR/feature-$NAME"
}

base_of() { git_root config --get "branch.$BRANCH.workflowbase" 2>/dev/null || true; }

registered() {
  # The worktree is registered at $WT on $BRANCH.
  git_root worktree list --porcelain | awk -v p="$WT" '$1=="worktree" && $2==p {found=1} END {exit !found}'
}

print_fields() {
  echo "path=$WT"
  echo "branch=$BRANCH"
  echo "base=$(base_of)"
}

ensure_excluded() {
  # Keep <tool dir>/worktrees/ out of the main checkout's status (local exclude, never committed).
  if ! git_root check-ignore -q "$WT_DIR/feature-$NAME"; then
    local common exclude
    common=$(git_root rev-parse --git-common-dir)
    case "$common" in /*) ;; *) common="$ROOT/$common" ;; esac
    exclude="$common/info/exclude"
    mkdir -p "$(dirname "$exclude")"
    printf '\n# workflow-implement worktrees (scripts/shared/worktree.sh)\n/%s/\n' "$WT_DIR" >> "$exclude"
  fi
}

cmd_create() {
  git_root rev-parse --verify -q HEAD >/dev/null || die "the repository has no commits yet" 2
  if registered; then
    print_fields
    echo "spec_copied=no"
    echo "resumed=yes"
    return
  fi
  [ ! -e "$WT" ] || die "$WT exists but is not a registered worktree; remove it or pick another spec folder" 2
  local base
  base=$(git_root symbolic-ref -q --short HEAD || git_root rev-parse HEAD)
  ensure_excluded
  if git_root show-ref --verify -q "refs/heads/$BRANCH"; then
    git_root worktree add "$WT" "$BRANCH" >/dev/null 2>&1 || die "git worktree add failed for existing branch $BRANCH" 4
  else
    git_root worktree add -b "$BRANCH" "$WT" HEAD >/dev/null 2>&1 || die "git worktree add failed" 4
  fi
  [ -n "$(base_of)" ] || git_root config "branch.$BRANCH.workflowbase" "$base"
  # A worktree only has committed files: bring an untracked or modified spec folder along.
  local copied=no
  if [ -d "$ROOT/$SPEC" ] && [ -n "$(git_root status --porcelain -- "$SPEC")" ]; then
    mkdir -p "$WT/$SPEC"
    cp -R "$ROOT/$SPEC/." "$WT/$SPEC/"
    copied=yes
  fi
  print_fields
  echo "spec_copied=$copied"
  echo "resumed=no"
}

cmd_status() {
  print_fields
  if registered; then echo "exists=yes"; else echo "exists=no"; fi
}

commit_changes() {
  if [ -z "$(git -C "$WT" status --porcelain)" ]; then
    echo "committed=no"
    return
  fi
  [ -n "$MESSAGE" ] || die "the worktree has changes: pass -m \"<commit message>\"" 1
  git -C "$WT" add -A
  git -C "$WT" commit -q -m "$MESSAGE" || die "git commit failed in $WT" 4
  echo "committed=yes"
  echo "commit=$(git -C "$WT" rev-parse --short HEAD)"
}

cmd_finish() {
  local action=$1
  registered || die "no worktree at $WT (run create first)" 2
  local base
  base=$(base_of)
  [ -n "$base" ] || die "unknown base branch of $BRANCH (branch.$BRANCH.workflowbase is not set)" 2
  commit_changes
  case "$action" in
    keep)
      print_fields
      ;;
    merge)
      local current
      current=$(git_root symbolic-ref -q --short HEAD || git_root rev-parse HEAD)
      [ "$current" = "$base" ] || die "the main checkout is on '$current', not on the base '$base'; switch back first" 2
      git_root merge-base --is-ancestor HEAD "$BRANCH" \
        || die "fast-forward of '$base' to $BRANCH is not possible; branch and worktree kept" 3
      # The spec folder was copied into the worktree when it was untracked or modified here, so
      # this checkout's copy would block the fast-forward. Stash it (kept, never dropped) first.
      local stashed=no
      if [ -n "$(git_root status --porcelain -- "$SPEC")" ]; then
        git_root stash push -q --include-untracked -m "worktree.sh: $SPEC before merging $BRANCH" -- "$SPEC" \
          || die "could not stash the main checkout's copy of $SPEC" 4
        stashed=yes
      fi
      if ! git_root merge -q --ff-only "$BRANCH"; then
        [ "$stashed" = no ] || git_root stash pop -q || true
        die "git merge --ff-only $BRANCH failed (local changes in the main checkout?); branch and worktree kept" 4
      fi
      [ "$stashed" = no ] || echo "spec_stash=$(git_root stash list -1 --format=%gd) (the main checkout's previous copy of $SPEC)"
      git_root worktree remove "$WT" || die "merged, but git worktree remove $WT failed" 4
      git_root branch -q -d "$BRANCH" || die "merged, but git branch -d $BRANCH failed" 4
      git_root config --unset "branch.$BRANCH.workflowbase" 2>/dev/null || true
      echo "merged_into=$base"
      echo "removed=yes"
      ;;
    pr)
      command -v gh >/dev/null 2>&1 || die "gh is not installed; push and open the PR by hand" 4
      git -C "$WT" push -q -u origin "$BRANCH" || die "git push failed" 4
      local title body url
      title=$(git -C "$WT" log -1 --format=%s)
      body="$WT/$SPEC/implementation-status.md"
      if [ -f "$body" ]; then
        url=$(cd "$WT" && gh pr create --head "$BRANCH" --base "$base" --title "$title" --body-file "$body") \
          || die "gh pr create failed (the branch is pushed)" 4
      else
        url=$(cd "$WT" && gh pr create --head "$BRANCH" --base "$base" --title "$title" --body "$title") \
          || die "gh pr create failed (the branch is pushed)" 4
      fi
      print_fields
      echo "pr_url=$url"
      ;;
    *) die "finish takes merge, pr or keep" ;;
  esac
}

[ $# -ge 1 ] || usage
while [ $# -gt 0 ]; do
  case "$1" in
    --root) [ $# -ge 2 ] || usage; ROOT=$2; shift 2 ;;
    --tool-dir) [ $# -ge 2 ] || usage; TOOL_DIR=$2; shift 2 ;;
    -h|--help) usage ;;
    *) break ;;
  esac
done
[ $# -ge 1 ] || usage
COMMAND=$1; shift
ACTION=""
if [ "$COMMAND" = "finish" ]; then
  [ $# -ge 1 ] || usage
  ACTION=$1; shift
fi
while [ $# -gt 0 ]; do
  case "$1" in
    --spec) [ $# -ge 2 ] || usage; SPEC=$2; shift 2 ;;
    -m) [ $# -ge 2 ] || usage; MESSAGE=$2; shift 2 ;;
    *) die "unknown argument: $1" ;;
  esac
done
resolve
case "$COMMAND" in
  create) cmd_create ;;
  status) cmd_status ;;
  finish) cmd_finish "$ACTION" ;;
  *) usage ;;
esac
