#!/usr/bin/env bash
# shellcheck disable=SC2046,SC2086  # report paths and build files are split on purpose
# verify.sh — run the quality gates of a project and record their real results.
#
# Canonical source: scripts/shared/verify.sh (repository root).
# Copies live in each skill's scripts/ folder; refresh them with scripts/sync-shared.sh.
#
# Every gate is a command that actually ran: the table records its exit code, and test
# counts / coverage come from the report files (JUnit XML, JaCoCo CSV, coverage JSON),
# never from memory. A gate the project does not configure is "NOT CONFIGURED", not passed.
#
# Usage:
#   verify.sh [--stack STACK]... [--project PATH[:STACK]]... [--root DIR] [--out FILE]
#             [--log-dir DIR] [--skip gate,gate] [--security]
#
#   STACK       java | node | react | nextjs | angular | python | ruby | php | go | rust | dotnet
#   --stack     stack(s) to verify at the root; repeatable. Default: detected from the project root
#               (fullstack projects get every detected stack).
#   --project   monorepo: a project folder (relative to --root) to verify, with its own stack(s)
#               detected there or given after a colon (apps/api:java); repeatable. The gates run
#               from that folder and the report names it: `java (apps/api)`. A unit that touches
#               several projects passes each one, to verify only those.
#   --root      project root (default: current directory).
#
# With neither --stack nor --project: the stacks of the root and, when the root has no build
# file of its own (or only groups workspaces: pnpm-workspace.yaml, turbo.json, nx.json, lerna.json,
# package.json "workspaces", a Cargo or uv workspace), every project below it (3 levels deep,
# skipping node_modules, target, build, dist, venvs and hidden folders). Paths with spaces are
# not supported.
#   --out       also write the Markdown report to FILE (e.g. .java-dev/verification.md).
#   --log-dir   where the full output of each gate goes (default: a new temp dir).
#   --skip      gates to skip: build, typecheck, static, lint, format, test, security, secrets.
#   --security  Java only: run OWASP Dependency-Check even when the build does not declare it
#               (slow: downloads the NVD database on first use).
#
# Gate kinds: blocker gates (build, typecheck, static, lint, format, test) fail the run;
# informational gates (security, secrets) only report findings.
# Exit codes: 0 every blocker gate passed or is not configured · 1 a blocker gate failed · 2 usage error.

set -uo pipefail

ROOT="."
OUT=""
LOG_DIR=""
SKIP=","
FORCE_SECURITY=0
STACKS=""
PROJECTS=""
TAG=""  # " (apps/api)" while a project of a monorepo is verified

usage() { sed -n '2,40p' "$0"; exit 2; }

while [ $# -gt 0 ]; do
  case "$1" in
    --stack) STACKS="$STACKS ${2:?--stack needs a value}"; shift 2 ;;
    --project) PROJECTS="$PROJECTS ${2:?--project needs a folder}"; shift 2 ;;
    --root) ROOT="${2:?--root needs a folder}"; shift 2 ;;
    --out) OUT="${2:?--out needs a file}"; shift 2 ;;
    --log-dir) LOG_DIR="${2:?--log-dir needs a folder}"; shift 2 ;;
    --skip) SKIP=",${2:?--skip needs a list},"; shift 2 ;;
    --security) FORCE_SECURITY=1; shift ;;
    -h|--help) usage ;;
    *) echo "unknown option: $1" >&2; usage ;;
  esac
done

cd "$ROOT" || { echo "cannot enter $ROOT" >&2; exit 2; }
ROOT_ABS=$(pwd)
[ -n "$LOG_DIR" ] || LOG_DIR=$(mktemp -d "${TMPDIR:-/tmp}/verify.XXXXXX")
mkdir -p "$LOG_DIR"
LOG_DIR=$(cd "$LOG_DIR" && pwd)
ROWS="$LOG_DIR/.rows"
FAILS="$LOG_DIR/.fails"
: >"$ROWS"; : >"$FAILS"
MARKER="$LOG_DIR/.start"
touch "$MARKER"

has() { local p; for p in "$@"; do ls $p >/dev/null 2>&1 && return 0; done; return 1; }   # glob-aware exists
mentions() { local pat="$1" f; shift; for f in "$@"; do [ -f "$f" ] && grep -qiE "$pat" "$f" && return 0; done; return 1; }
skipped() { case "$SKIP" in *",$1,"*) return 0 ;; esac; return 1; }

# row <stack> <gate> <command> <result> <details> <log>
row() { printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$1$TAG" "$2" "$3" "$4" "$5" "$6" >>"$ROWS"; }

# run_gate <stack> <gate> <kind: blocker|info> <details-fn or -> <command...>
# Runs the command through bash -c, logs everything, records the row.
run_gate() {
  local stack="$1" gate="$2" kind="$3" detail_fn="$4"; shift 4
  local cmd="$*" start rc result details="" log
  log="$LOG_DIR/$(printf '%s' "$stack$TAG" | tr -c 'A-Za-z0-9._-' '_')-$gate.log"
  if skipped "$gate"; then row "$stack" "$gate" "$cmd" "SKIPPED" "--skip" "-"; return 0; fi
  echo ">> [$stack$TAG] $gate: $cmd" >&2
  start=$SECONDS
  CI=true bash -c "$cmd" >"$log" 2>&1
  rc=$?
  if [ "$detail_fn" != "-" ]; then details=$($detail_fn "$log" 2>/dev/null); fi
  if [ $rc -eq 0 ]; then
    result="PASS"
  elif [ $rc -eq 127 ]; then
    result="NOT INSTALLED"; details="command not found (exit 127)${details:+; $details}"
  elif [ "$kind" = "info" ]; then
    result="FINDINGS"
  else
    result="FAIL"
    { printf '### [%s] %s — exit %s\n\n```\n' "$stack$TAG" "$gate" "$rc"; tail -n 40 "$log"; printf '```\n\n'; } >>"$FAILS"
  fi
  details="exit $rc, $((SECONDS - start))s${details:+; $details}"
  row "$stack" "$gate" "$cmd" "$result" "$details" "$log"
}

not_configured() { skipped "$2" && { row "$1" "$2" "-" "SKIPPED" "--skip" "-"; return; }; row "$1" "$2" "-" "NOT CONFIGURED" "$3" "-"; }

# ---------- report parsers ----------

junit_counts() {
  # junit_counts <file>... : sum the <testsuite> attributes of JUnit XML reports.
  [ $# -gt 0 ] || return 1
  awk '
    function attr(s, name,   r) {
      if (match(s, name "=\"[0-9]+\"")) { r = substr(s, RSTART, RLENGTH); gsub(/[^0-9]/, "", r); return r + 0 }
      return 0
    }
    /<testsuite[ >]/ {
      line = $0; sub(/.*<testsuite[ >]/, "", line)
      t += attr(line, "tests"); f += attr(line, "failures"); e += attr(line, "errors"); s += attr(line, "skipped")
      n++
    }
    END { if (n) printf "tests: %d passed, %d failed, %d skipped, %d total", t - f - e - s, f + e, s, t; else exit 1 }
  ' "$@"
}

fresh() { # files newer than the start marker
  local f
  for f in "$@"; do [ -f "$f" ] && [ "$f" -nt "$MARKER" ] && echo "$f"; done
}

jacoco_line_coverage() {
  # jacoco_line_coverage <csv>... : LINE_MISSED is column 8, LINE_COVERED column 9.
  awk -F, 'FNR > 1 { m += $8; c += $9 } END { if (m + c) printf "line coverage %.1f%%", 100 * c / (m + c); else exit 1 }' "$@"
}

json_pct() {
  # json_pct <file> <key path regex>: first "pct" (coverage-summary) or percent_covered (coverage.py).
  grep -oE "$2" "$1" | head -n 1 | grep -oE '[0-9]+(\.[0-9]+)?$'
}

# ---------- Java ----------

java_test_details() {
  local files c cov
  files=$(fresh $(ls target/surefire-reports/TEST-*.xml */target/surefire-reports/TEST-*.xml \
    build/test-results/test/*.xml */build/test-results/test/*.xml 2>/dev/null))
  c=$(junit_counts $files) || c="no JUnit report found"
  files=$(fresh $(ls target/site/jacoco/jacoco.csv */target/site/jacoco/jacoco.csv \
    build/reports/jacoco/test/jacocoTestReport.csv */build/reports/jacoco/test/jacocoTestReport.csv 2>/dev/null))
  cov=$( [ -n "$files" ] && jacoco_line_coverage $files ) || cov=""
  echo "$c${cov:+; $cov}"
}

# Java only: hardcoded credentials in main sources and resources (src/test is ignored; ${VAR}
# placeholders are not findings). Heuristic: it reports candidates, a human decides.
java_secrets_scan() {
  skipped secrets && { row java secrets "-" "SKIPPED" "--skip" "-"; return; }
  [ -d src ] || { not_configured java secrets "no src/ folder"; return; }
  run_gate java secrets info - 'hits=$(grep -rnIiE "(password|passwd|secret|api[_-]?key|token)[a-z_.-]*[[:space:]]*[=:][[:space:]]*[\"'"'"']?[A-Za-z0-9/+_.-]{8,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}" src --include="*.java" --include="*.yml" --include="*.yaml" --include="*.properties" --exclude-dir=test | grep -v "\${"); [ -z "$hits" ] || { echo "$hits"; exit 1; }'
}

verify_java() {
  local build_files mvn="" gradle=""
  if [ -f pom.xml ]; then
    if [ -x ./mvnw ]; then mvn="./mvnw"; else mvn="mvn"; fi
    mvn="$mvn -B -ntp"
  elif has "build.gradle*"; then
    if [ -x ./gradlew ]; then gradle="./gradlew"; else gradle="gradle"; fi
    gradle="$gradle --console=plain"
  else
    not_configured java build "no pom.xml or build.gradle"; return
  fi
  build_files=$(ls pom.xml */pom.xml build.gradle* */build.gradle* 2>/dev/null)

  if [ -n "$mvn" ]; then
    run_gate java build blocker - "$mvn -DskipTests clean verify"
    local goals=""
    mentions 'spotbugs-maven-plugin' $build_files && goals="$goals spotbugs:check"
    mentions 'maven-pmd-plugin' $build_files && goals="$goals pmd:check"
    mentions 'maven-checkstyle-plugin' $build_files && goals="$goals checkstyle:check"
    if [ -n "$goals" ]; then run_gate java static blocker - "$mvn -DskipTests compile$goals"
    else not_configured java static "no SpotBugs, PMD or Checkstyle plugin in the POM"; fi
    # The coverage report runs even when tests fail; the gate keeps the test exit code.
    if mentions 'jacoco-maven-plugin' $build_files; then
      run_gate java test blocker java_test_details "$mvn test; rc=\$?; $mvn -q jacoco:report >/dev/null 2>&1; exit \$rc"
    else
      run_gate java test blocker java_test_details "$mvn test"
    fi
    if mentions 'dependency-check-maven' $build_files || [ $FORCE_SECURITY -eq 1 ]; then
      run_gate java security info - "$mvn org.owasp:dependency-check-maven:check"
    else not_configured java security "Dependency-Check not in the POM (use --security to force)"; fi
  else
    run_gate java build blocker - "$gradle assemble"
    local tasks=""
    mentions 'checkstyle' $build_files && tasks="$tasks checkstyleMain"
    mentions '(^|[^a-z])pmd' $build_files && tasks="$tasks pmdMain"
    mentions 'spotbugs' $build_files && tasks="$tasks spotbugsMain"
    if [ -n "$tasks" ]; then run_gate java static blocker - "$gradle$tasks"
    else not_configured java static "no Checkstyle, PMD or SpotBugs plugin in the build"; fi
    if mentions 'jacoco' $build_files; then
      run_gate java test blocker java_test_details "$gradle test; rc=\$?; $gradle jacocoTestReport -x test >/dev/null 2>&1; exit \$rc"
    else
      run_gate java test blocker java_test_details "$gradle test"
    fi
    if mentions 'dependencycheck' $build_files || [ $FORCE_SECURITY -eq 1 ]; then
      run_gate java security info - "$gradle dependencyCheckAnalyze"
    else not_configured java security "Dependency-Check plugin not in the build (use --security to force)"; fi
  fi
  java_secrets_scan
}

# ---------- Node.js / React / Next.js ----------

pkg_script() {
  # pkg_script <name>: print the script body from package.json, if any.
  if command -v node >/dev/null 2>&1; then
    node -e 'const s=(require("./package.json").scripts||{})[process.argv[1]]; if (s) console.log(s)' "$1" 2>/dev/null
  elif command -v jq >/dev/null 2>&1; then
    jq -r --arg n "$1" '.scripts[$n] // empty' package.json
  fi
}

node_test_details() {
  local log="$1" c="" cov="" files
  files=$(fresh $(ls junit.xml reports/junit*.xml test-results/*.xml 2>/dev/null))
  [ -n "$files" ] && c=$(junit_counts $files)
  if [ -z "$c" ]; then
    # Jest: "Tests:       1 failed, 5 passed, 6 total"  · Vitest: "Tests  5 passed | 1 failed (6)"
    c=$(strip_ansi <"$log" | grep -E '^[[:space:]]*Tests:?[[:space:]]' | tail -n 1 | sed 's/^[[:space:]]*//')
    [ -n "$c" ] || c=$(strip_ansi <"$log" | grep -E '^# (pass|fail|tests) [0-9]+' | tr '\n' ' ')
    [ -n "$c" ] || c="counts not found in the output (see log)"
  fi
  files=$(fresh coverage/coverage-summary.json)
  [ -n "$files" ] && cov=$(json_pct "$files" '"lines": *\{[^}]*"pct": *[0-9.]+') && cov="line coverage $cov%"
  echo "$c${cov:+; $cov}"
}

strip_ansi() { tr -d '\033' | sed 's/\[[0-9;]*m//g'; }

audit_details() { strip_ansi <"$1" | grep -iE '[0-9]+ vulnerabilit|found [0-9]+|no known vulnerabilities' | tail -n 1; }

verify_node() {
  local stack="$1" pm run s
  [ -f package.json ] || { not_configured "$stack" build "no package.json"; return; }
  if [ -f pnpm-lock.yaml ]; then pm=pnpm; elif [ -f yarn.lock ]; then pm=yarn
  elif [ -f bun.lockb ] || [ -f bun.lock ]; then pm=bun; else pm=npm; fi
  run="$pm run"

  if [ -n "$(pkg_script typecheck)" ]; then run_gate "$stack" typecheck blocker - "$run typecheck"
  elif [ -n "$(pkg_script type-check)" ]; then run_gate "$stack" typecheck blocker - "$run type-check"
  elif [ -f tsconfig.json ] && [ -x node_modules/.bin/tsc ]; then run_gate "$stack" typecheck blocker - "node_modules/.bin/tsc --noEmit"
  else not_configured "$stack" typecheck "no typecheck script and no local TypeScript"; fi

  if [ -n "$(pkg_script lint)" ]; then run_gate "$stack" lint blocker - "$run lint"
  else not_configured "$stack" lint "no lint script"; fi

  if [ -n "$(pkg_script build)" ]; then run_gate "$stack" build blocker - "$run build"
  else not_configured "$stack" build "no build script"; fi

  s=$(pkg_script test)
  if [ -n "$s" ] && ! printf '%s' "$s" | grep -q 'no test specified'; then
    run_gate "$stack" test blocker node_test_details "$run test"
  else not_configured "$stack" test "no test script"; fi

  case "$pm" in
    npm) run_gate "$stack" security info audit_details "npm audit --omit=dev" ;;
    pnpm) run_gate "$stack" security info audit_details "pnpm audit --prod" ;;
    yarn) run_gate "$stack" security info audit_details "yarn npm audit --environment production 2>/dev/null || yarn audit --groups dependencies" ;;
    bun) not_configured "$stack" security "no audit command for bun" ;;
  esac
}

# ---------- Python ----------

py_test_details() {
  local c cov=""
  c=$(junit_counts "$LOG_DIR/pytest-junit.xml") || c="no JUnit report (see log)"
  [ -f "$LOG_DIR/coverage.json" ] && cov=$(json_pct "$LOG_DIR/coverage.json" '"totals": *\{[^}]*"percent_covered": *[0-9.]+') \
    && cov="line coverage $(printf '%.1f' "$cov")%"
  echo "$c${cov:+; $cov}"
}

verify_python() {
  local p="" cfg cov=""
  rm -f "$LOG_DIR/pytest-junit.xml" "$LOG_DIR/coverage.json"  # another project's reports must not leak in
  cfg=$(ls pyproject.toml setup.cfg tox.ini requirements*.txt requirements/*.txt Pipfile 2>/dev/null)
  if [ -f uv.lock ] && command -v uv >/dev/null 2>&1; then p="uv run "
  elif [ -f poetry.lock ] && command -v poetry >/dev/null 2>&1; then p="poetry run "
  elif [ -f Pipfile.lock ] && command -v pipenv >/dev/null 2>&1; then p="pipenv run "; fi

  if mentions '\[tool\.ruff|(^|[^a-z-])ruff([^a-z-]|$)' $cfg || has ruff.toml .ruff.toml; then
    run_gate python lint blocker - "${p}ruff check ."
    run_gate python format blocker - "${p}ruff format --check ."
  else not_configured python lint "ruff not configured"; fi

  if mentions '\[tool\.mypy|(^|[^a-z-])mypy([^a-z-]|$)' $cfg || has mypy.ini .mypy.ini; then
    if mentions '^[[:space:]]*files[[:space:]]*=' pyproject.toml mypy.ini setup.cfg; then run_gate python typecheck blocker - "${p}mypy"
    else run_gate python typecheck blocker - "${p}mypy ."; fi
  elif mentions '\[tool\.pyright' $cfg || has pyrightconfig.json; then
    run_gate python typecheck blocker - "${p}pyright"
  else not_configured python typecheck "mypy/pyright not configured"; fi

  if mentions 'pytest' $cfg || has pytest.ini conftest.py tests/conftest.py; then
    mentions 'pytest-cov' $cfg && cov=" --cov --cov-report=json:$LOG_DIR/coverage.json"
    run_gate python test blocker py_test_details "${p}pytest -q --junitxml=$LOG_DIR/pytest-junit.xml$cov"
  else not_configured python test "pytest not configured"; fi

  if mentions 'pip-audit' $cfg || command -v pip-audit >/dev/null 2>&1; then
    run_gate python security info - "${p}pip-audit"
  elif mentions 'bandit' $cfg; then
    run_gate python security info - "${p}bandit -q -r . -x ./.venv,./tests,./node_modules"
  else not_configured python security "pip-audit/bandit not available"; fi
}

# ---------- Go, Rust, .NET, Ruby, PHP ----------

go_test_details() { echo "packages: $(grep -c '^ok' "$1") ok, $(grep -c '^FAIL' "$1") failed"; }

verify_go() {
  [ -f go.mod ] || { not_configured go build "no go.mod"; return; }
  run_gate go build blocker - "go build ./..."
  run_gate go static blocker - "go vet ./..."
  if command -v golangci-lint >/dev/null 2>&1 && has .golangci.yml .golangci.yaml .golangci.toml; then
    run_gate go lint blocker - "golangci-lint run"
  else not_configured go lint "golangci-lint not configured"; fi
  run_gate go test blocker go_test_details "go test ./..."
  if command -v govulncheck >/dev/null 2>&1; then run_gate go security info - "govulncheck ./..."
  else not_configured go security "govulncheck not installed"; fi
}

verify_rust() {
  [ -f Cargo.toml ] || { not_configured rust build "no Cargo.toml"; return; }
  run_gate rust build blocker - "cargo build --all-targets"
  if cargo fmt --version >/dev/null 2>&1; then run_gate rust format blocker - "cargo fmt --check"
  else not_configured rust format "rustfmt not installed"; fi
  if cargo clippy --version >/dev/null 2>&1; then run_gate rust static blocker - "cargo clippy --all-targets -- -D warnings"
  else not_configured rust static "clippy not installed"; fi
  run_gate rust test blocker - "cargo test"
  if cargo audit --version >/dev/null 2>&1; then run_gate rust security info - "cargo audit"
  else not_configured rust security "cargo-audit not installed"; fi
}

verify_dotnet() {
  has "*.sln" "*.slnx" "*.csproj" "*.fsproj" || { not_configured dotnet build "no solution or project file"; return; }
  run_gate dotnet build blocker - "dotnet build --nologo -v q"
  run_gate dotnet test blocker - "dotnet test --nologo --no-build"
  run_gate dotnet security info - "dotnet list package --vulnerable --include-transitive"
}

verify_ruby() {
  [ -f Gemfile ] || { not_configured ruby build "no Gemfile"; return; }
  if has .rubocop.yml; then run_gate ruby lint blocker - "bundle exec rubocop"
  else not_configured ruby lint "no .rubocop.yml"; fi
  if [ -d spec ] || has .rspec; then run_gate ruby test blocker - "bundle exec rspec"
  elif [ -d test ]; then run_gate ruby test blocker - "bundle exec rake test"
  else not_configured ruby test "no spec/ or test/ folder"; fi
  if command -v bundler-audit >/dev/null 2>&1; then run_gate ruby security info - "bundler-audit check"
  else not_configured ruby security "bundler-audit not installed"; fi
}

verify_php() {
  [ -f composer.json ] || { not_configured php build "no composer.json"; return; }
  if [ -x vendor/bin/phpstan ] && has phpstan.neon phpstan.neon.dist; then run_gate php static blocker - "vendor/bin/phpstan analyse --no-progress"
  else not_configured php static "phpstan not configured"; fi
  if [ -x vendor/bin/phpcs ] && has phpcs.xml phpcs.xml.dist; then run_gate php lint blocker - "vendor/bin/phpcs"
  else not_configured php lint "phpcs not configured"; fi
  if mentions '"test"[[:space:]]*:' composer.json; then run_gate php test blocker - "composer test"
  elif [ -x vendor/bin/phpunit ]; then run_gate php test blocker - "vendor/bin/phpunit"
  else not_configured php test "no composer test script and no phpunit"; fi
  run_gate php security info - "composer audit"
}

# ---------- detection and report ----------

# groups packages without being a project itself
is_container() {
  has pnpm-workspace.yaml turbo.json nx.json lerna.json && return 0
  mentions '"workspaces"' package.json && return 0
  mentions '\[tool\.uv\.workspace\]' pyproject.toml && return 0
  return 1
}

# stacks whose own signals are in the current folder
detect() {
  local found=""
  has pom.xml "build.gradle*" && found="$found java"
  if [ -f package.json ]; then
    if has angular.json; then found="$found angular"
    elif has nest-cli.json; then found="$found node"
    elif has "next.config.*"; then found="$found nextjs"
    elif has src/App.tsx src/App.jsx; then found="$found react"
    elif ! is_container; then found="$found node"; fi
  fi
  has pyproject.toml Pipfile requirements.txt && found="$found python"
  has Gemfile && found="$found ruby"
  has composer.json && found="$found php"
  has go.mod && found="$found go"
  if has Cargo.toml && ! { mentions '^\[workspace\]' Cargo.toml && ! mentions '^\[package\]' Cargo.toml; }; then found="$found rust"; fi
  has "*.csproj" "*.fsproj" "*.sln" "*.slnx" && found="$found dotnet"
  echo "$found"
}

family() { case "$1" in node|nextjs|react|angular) echo node ;; *) echo "$1" ;; esac; }

# "path:stack" of every project: the root's own stacks, else (monorepo) those of the folders below
find_projects() {
  local found dir s fam taken p fs
  found=$(detect)
  if [ -n "$(echo $found)" ]; then
    for s in $found; do echo ".:$s"; done
    return
  fi
  taken=$(mktemp "${TMPDIR:-/tmp}/verify-projects.XXXXXX")
  while IFS= read -r dir; do
    dir="${dir#./}"
    found=$(cd "$dir" && detect)
    for s in $found; do
      fam=$(family "$s")
      while IFS=: read -r p fs; do
        case "$dir/" in "$p"/*) [ "$(family "$fs")" = "$fam" ] && continue 2 ;; esac
      done <"$taken"
      echo "$dir:$s" >>"$taken"
    done
  done < <(find . -mindepth 1 -maxdepth 3 -type d \( -name node_modules -o -name target -o -name build -o -name dist \
             -o -name out -o -name venv -o -name env -o -name vendor -o -name coverage -o -name site-packages \
             -o -name __pycache__ -o -name '.*' \) -prune -o -type d -print | sort)
  cat "$taken"; rm -f "$taken"
}

TARGETS=""  # "path:stack" tokens: where each gate set runs
if [ -n "$(echo $PROJECTS)" ]; then
  for pr in $PROJECTS; do
    path="${pr%%:*}"; path="${path#./}"; path="${path%/}"; [ -n "$path" ] || path="."
    [ -d "$ROOT_ABS/$path" ] || { echo "no such project folder: $path" >&2; exit 2; }
    if [ "$pr" != "${pr%%:*}" ]; then TARGETS="$TARGETS $path:${pr#*:}"; continue; fi
    found=$(cd "$ROOT_ABS/$path" && detect)
    [ -n "$(echo $found)" ] || { echo "no stack detected in $path (use $path:STACK)" >&2; exit 2; }
    for s in $found; do TARGETS="$TARGETS $path:$s"; done
  done
elif [ -n "$(echo $STACKS)" ]; then
  for s in $STACKS; do TARGETS="$TARGETS .:$s"; done
else
  TARGETS=$(find_projects | tr '\n' ' ')
fi
[ -n "$(echo $TARGETS)" ] || { echo "no stack detected in $ROOT_ABS (use --stack or --project)" >&2; exit 2; }

STACKS=""
for t in $TARGETS; do
  path="${t%%:*}"; s="${t#*:}"
  cd "$ROOT_ABS/$path" || { echo "cannot enter $path" >&2; exit 2; }
  TAG=""; [ "$path" = "." ] || TAG=" ($path)"
  STACKS="$STACKS $s$TAG"
  case "$s" in
    java) verify_java ;;
    node|react|nextjs|angular) verify_node "$s" ;;
    python) verify_python ;;
    go) verify_go ;;
    rust) verify_rust ;;
    dotnet) verify_dotnet ;;
    ruby) verify_ruby ;;
    php) verify_php ;;
    *) echo "unknown stack: $s" >&2; exit 2 ;;
  esac
done
cd "$ROOT_ABS" || exit 2
TAG=""

blockers_failed=$(awk -F'\t' '$4 == "FAIL"' "$ROWS" | wc -l | tr -d ' ')

report() {
  echo "# Verification Results"
  echo
  echo "Run by \`verify.sh\` on $(date '+%Y-%m-%d %H:%M') · root: \`$ROOT_ABS\` · stacks:$STACKS"
  echo
  echo "| Stack | Gate | Command | Result | Details |"
  echo "|-------|------|---------|--------|---------|"
  awk -F'\t' '{ gsub(/\|/, "\\|", $3); gsub(/\|/, "\\|", $5); printf "| %s | %s | `%s` | %s | %s |\n", $1, $2, $3, $4, $5 }' "$ROWS"
  echo
  if [ "$blockers_failed" -gt 0 ]; then
    echo "**Blocking gates failed: $blockers_failed.** Tail of each failing log:"
    echo
    cat "$FAILS"
  else
    echo "**No blocking gate failed.** NOT CONFIGURED / NOT INSTALLED gates were not run; FINDINGS are informational."
  fi
  echo
  echo "Full logs: \`$LOG_DIR\`"
}

if [ -n "$OUT" ]; then
  mkdir -p "$(dirname "$OUT")"
  report | tee "$OUT"
else
  report
fi

[ "$blockers_failed" -eq 0 ]
