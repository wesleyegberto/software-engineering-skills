#!/usr/bin/env bash
# feature-session.sh — deterministic session state for the *-feature-development skills.
#
# Canonical source: scripts/shared/feature-session.sh (repository root).
# Copies live in each skill's scripts/ folder; refresh them with scripts/sync-shared.sh.
#
# The session lives in .<stack>-dev/ at the project root (run from there, or pass --root).
# state.json is written only by this script, so the skills never hand-edit JSON,
# timestamps, slugs or the fix-round counter.
#
# Usage:
#   feature-session.sh <stack> status                 # none | in_progress | paused | complete (+ fields)
#   feature-session.sh <stack> init "<feature text>"  # create .<stack>-dev/state.json
#   feature-session.sh <stack> archive                # move the current session to .<stack>-dev/archive/<ts>/
#   feature-session.sh <stack> step <step> [<phase>]  # set current_step (e.g. 4, checkpoint-2) and phase
#   feature-session.sh <stack> done <step>            # add <step> to completed_steps
#   feature-session.sh <stack> fix-round              # +1 fix round; exit 3 when the limit (2) is reached
#   feature-session.sh <stack> pause                  # status=paused (resumable; resume sets in_progress)
#   feature-session.sh <stack> resume                 # status=in_progress
#   feature-session.sh <stack> finish [--dest DIR] [--only "a.md b.md"]
#                                                     # status=complete, move artifacts, remove .<stack>-dev/
#   feature-session.sh slug "<text>"                  # print the kebab-case slug of a text
#
# Stacks: java, node, python, react, nextjs.
# Exit codes: 0 ok · 1 usage error · 2 session state does not allow the command · 3 fix-round limit reached.

set -euo pipefail

MAX_FIX_ROUNDS=2
ROOT="."

die() { echo "error: $*" >&2; exit "${2:-1}"; }

now_iso() { date -u +%Y-%m-%dT%H:%M:%SZ; }

json_escape() {
  # Escape a string for a JSON value: backslash, quote, tab, CR, newline.
  local tab=$'\t' cr=$'\r'
  printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' -e "s/$tab/\\\\t/g" -e "s/$cr//g" | awk 'BEGIN{ORS=""} NR>1{print "\\n"} {print}'
}

slugify() {
  # First line of the text, transliterated to ASCII, lowercase, non-alphanumerics to '-',
  # at most 60 characters, cut at a hyphen when possible.
  local text first ascii slug
  text="$1"
  first=$(printf '%s\n' "$text" | sed -n '/[^[:space:]]/{p;q;}')
  if command -v python3 >/dev/null 2>&1; then
    ascii=$(printf '%s' "$first" | python3 -c 'import sys,unicodedata;print(unicodedata.normalize("NFKD",sys.stdin.read()).encode("ascii","ignore").decode())')
  else
    ascii=$(printf '%s' "$first" | sed -e 'y/áàâãäåÁÀÂÃÄÅéèêëÉÈÊËíìîïÍÌÎÏóòôõöÓÒÔÕÖúùûüÚÙÛÜçÇñÑ/aaaaaaAAAAAAeeeeEEEEiiiiIIIIoooooOOOOOuuuuUUUUcCnN/')
  fi
  slug=$(printf '%s' "$ascii" | tr '[:upper:]' '[:lower:]' | sed -e 's/[^a-z0-9]\{1,\}/-/g' -e 's/^-//' -e 's/-$//')
  if [ "${#slug}" -gt 60 ]; then
    slug=${slug:0:60}
    case "$slug" in *-*) slug=${slug%-*} ;; esac
  fi
  [ -n "$slug" ] || slug="feature"
  printf '%s\n' "$slug"
}

# ---------- state.json access (only the format this script writes) ----------

get() {
  # get <key>: raw value of a top-level key (strings without quotes, still JSON-escaped).
  sed -n "s/^  \"$1\": \(.*\)$/\1/p" "$STATE" | sed -e 's/,$//' -e 's/^"//' -e 's/"$//' | head -n 1
}

write_state() {
  # write_state feature slug date status step phase completed fix_rounds started
  local tmp
  tmp=$(mktemp "$DIR/.state.XXXXXX")
  cat >"$tmp" <<EOF
{
  "feature": "$1",
  "slug": "$2",
  "date": "$3",
  "status": "$4",
  "current_step": $5,
  "current_phase": $6,
  "completed_steps": [$7],
  "fix_rounds": $8,
  "started_at": "$9",
  "last_updated": "$(now_iso)"
}
EOF
  mv "$tmp" "$STATE"
}

load() {
  [ -f "$STATE" ] || die "no session in $DIR (run init first)" 2
  F_FEATURE=$(get feature); F_SLUG=$(get slug); F_DATE=$(get date); F_STATUS=$(get status)
  F_STEP=$(get current_step); F_PHASE=$(get current_phase)
  F_DONE=$(get completed_steps | sed -e 's/^\[//' -e 's/\]$//')
  F_FIX=$(get fix_rounds); F_STARTED=$(get started_at)
  [ -n "$F_FIX" ] || F_FIX=0
  [ -n "$F_PHASE" ] || F_PHASE=1
}

save() {
  write_state "$F_FEATURE" "$F_SLUG" "$F_DATE" "$F_STATUS" "$(json_scalar "$F_STEP")" \
    "$(json_scalar "$F_PHASE")" "$F_DONE" "$F_FIX" "$F_STARTED"
}

json_scalar() {
  # Numbers stay bare; anything else (checkpoint-2) becomes a JSON string.
  case "$1" in
    ''|*[!0-9]*) printf '"%s"' "$(json_escape "$1")" ;;
    *) printf '%s' "$1" ;;
  esac
}

# ---------- commands ----------

cmd_status() {
  if [ ! -f "$STATE" ]; then echo "status=none dir=$DIR"; return 0; fi
  load
  printf 'status=%s dir=%s step=%s phase=%s fix_rounds=%s/%s completed=[%s] slug=%s date=%s\n' \
    "$F_STATUS" "$DIR" "$F_STEP" "$F_PHASE" "$F_FIX" "$MAX_FIX_ROUNDS" "$F_DONE" "$F_SLUG" "$F_DATE"
  printf 'feature=%s\n' "$(printf '%s' "$F_FEATURE" | sed 's/\\n.*//' | cut -c1-120)"
}

cmd_init() {
  local feature="${1:-}"
  [ -n "$feature" ] || die "init needs the feature text"
  if [ -f "$STATE" ]; then
    die "a session already exists in $DIR ($(get status)); resume it or run archive first" 2
  fi
  mkdir -p "$DIR"
  write_state "$(json_escape "$feature")" "$(slugify "$feature")" "$(date +%Y-%m-%d)" \
    in_progress 1 1 "" 0 "$(now_iso)"
  cmd_status
}

cmd_archive() {
  [ -d "$DIR" ] || die "nothing to archive: $DIR does not exist" 2
  local dest n=0
  dest="$DIR/archive/$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$dest"
  for f in "$DIR"/* "$DIR"/.[!.]*; do
    [ -e "$f" ] || continue
    [ "$f" = "$DIR/archive" ] && continue
    mv "$f" "$dest/"; n=$((n + 1))
  done
  echo "archived $n file(s) to $dest"
}

cmd_step() {
  [ -n "${1:-}" ] || die "step needs a value"
  load
  F_STEP="$1"
  if [ -n "${2:-}" ]; then F_PHASE="$2"; fi
  save; cmd_status
}

cmd_done() {
  [ -n "${1:-}" ] || die "done needs a step"
  load
  local v
  v=$(json_scalar "$1")
  case ", $F_DONE," in
    *", $v,"*) ;;
    *) if [ -z "$F_DONE" ]; then F_DONE="$v"; else F_DONE="$F_DONE, $v"; fi ;;
  esac
  save; cmd_status
}

cmd_fix_round() {
  load
  if [ "$F_FIX" -ge "$MAX_FIX_ROUNDS" ]; then
    echo "fix_rounds=$F_FIX/$MAX_FIX_ROUNDS limit reached: stop and report the remaining problems" >&2
    exit 3
  fi
  F_FIX=$((F_FIX + 1)); save
  echo "fix_rounds=$F_FIX/$MAX_FIX_ROUNDS"
}

cmd_set_status() {
  load
  F_STATUS="$1"; save; cmd_status
}

cmd_finish() {
  local dest="" only=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --dest) dest="${2:?--dest needs a folder}"; shift 2 ;;
      --only) only="${2:?--only needs a file list}"; shift 2 ;;
      *) die "unknown finish option: $1" ;;
    esac
  done
  load
  F_STATUS=complete; save
  [ -n "$dest" ] || dest="$ROOT/.specs/features/$F_DATE-$F_SLUG/artifacts/$STACK"
  mkdir -p "$dest"

  local moved=() skipped=() f name
  if [ -n "$only" ]; then
    for name in $only; do
      f="$DIR/$name"
      if [ -e "$f" ]; then
        if [ -e "$dest/$name" ]; then skipped+=("$name"); else mv "$f" "$dest/"; moved+=("$name"); fi
      else
        skipped+=("$name (missing)")
      fi
    done
    # Workflow mode: everything else in the temp dir is a working copy.
    rm -rf "$DIR"
  else
    for f in "$DIR"/*.md "$STATE"; do
      [ -e "$f" ] || continue
      name=$(basename "$f")
      if [ -e "$dest/$name" ]; then skipped+=("$name"); else mv "$f" "$dest/"; moved+=("$name"); fi
    done
    rmdir "$DIR" 2>/dev/null || echo "kept $DIR (archive/ or name clashes left files there)"
  fi
  echo "dest=$dest"
  [ ${#moved[@]} -gt 0 ] && echo "moved: ${moved[*]}"
  [ ${#skipped[@]} -gt 0 ] && echo "not moved (already in dest or missing): ${skipped[*]}"
  return 0
}

# ---------- entry point ----------

[ $# -ge 1 ] || { sed -n '2,26p' "$0"; exit 1; }

if [ "$1" = "slug" ]; then
  [ -n "${2:-}" ] || die "slug needs a text"
  slugify "$2"; exit 0
fi

STACK="$1"; shift
case "$STACK" in
  java|node|python|react|nextjs) ;;
  *) die "unknown stack '$STACK' (java, node, python, react, nextjs)" ;;
esac

if [ "${1:-}" = "--root" ]; then ROOT="${2:?--root needs a folder}"; shift 2; fi
DIR="$ROOT/.$STACK-dev"
STATE="$DIR/state.json"

CMD="${1:-status}"; [ $# -gt 0 ] && shift
case "$CMD" in
  status)    cmd_status ;;
  init)      cmd_init "${1:-}" ;;
  archive)   cmd_archive ;;
  step)      cmd_step "${1:-}" "${2:-}" ;;
  done)      cmd_done "${1:-}" ;;
  fix-round) cmd_fix_round ;;
  pause)     cmd_set_status paused ;;
  resume)    cmd_set_status in_progress ;;
  finish)    cmd_finish "$@" ;;
  *) die "unknown command '$CMD'" ;;
esac
