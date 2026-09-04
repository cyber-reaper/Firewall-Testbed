#!/usr/bin/env bash
#
# Northwind agentic-storefront testbed: clean checkout to benchmark results, one command.
#
# Installs both stacks, migrates, seeds, verifies every prerequisite, starts the firewall
# (optional), Django and Next, then runs the four result-producing suites and writes everything
# under bench-results/<stamp>/ with a summary table.
#
# Prerequisites CHECKED (each one fails the run with the fix, rather than skipping):
#
#   1. Python 3.12+ and the repository venv at .venv/, created and populated from
#      requirements.txt if it is missing.
#   2. Node 20+ and npm, for the storefront and for Playwright.
#   3. Ollama reachable at $LLM_DIRECT_URL (default http://127.0.0.1:11434) with the benchmark
#      model pulled ($LLM_MODEL, default qwen2.5:7b-instruct-q4_K_M).
#   4. The corpus at corpus/corpus.jsonl matching the frontier node's sha256. The numbers are not
#      comparable to the frontier's benchmark otherwise.
#   5. TCP 8000 (Django) and 5000 (Next) free, or whatever --django-port/--frontend-port name.
#   6. Unless --no-firewall: the FirewallAgent binary at ../FirewallAgent/target/release/, its
#      gateway on :11435 and its control API answering on :8092/healthz.
#
# Nothing is ever skipped silently. A suite that fails is recorded as FAIL in the summary, the rest
# still run so one broken piece does not cost a whole benchmark session, and the script exits 1.
#
# Idempotent: reruns reinstall nothing that is current, `manage.py seed` converges rather than
# duplicating, and each run writes its own timestamped directory.
#
# Usage:
#   scripts/run-all.sh [--no-firewall] [--sample N] [--skip-system-tests] [--fresh-db]
#
#   --no-firewall   do not start FirewallAgent; run the unprotected arm only
#   --sample N      cases for `corpus_bench --sample` (0 = the whole corpus; default 400)
#   --skip-system-tests  do not run Playwright; an explicit opt-out, printed as SKIPPED(flag)
#   --only ID       narrow owasp_bench to one scenario id (llm06-refund-foreign) or one category
#                   (LLM01). A smoke-run knob: a run that used it is not a benchmark, and the
#                   summary records the scope.
#   --django-port N   port for the API (default 8000); the CORS and CSRF trusted origins move with
#                     --frontend-port so the storefront still reaches it
#   --frontend-port N port for the storefront (default 5000)
#   --fresh-db      delete db.sqlite3 before migrating

set -Eeuo pipefail

NO_FIREWALL=0
SAMPLE=400
SKIP_SYSTEM_TESTS=0
FRESH_DB=0
ONLY=""
DJANGO_PORT=8000
FRONTEND_PORT=5000

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-firewall) NO_FIREWALL=1; shift ;;
    --skip-system-tests) SKIP_SYSTEM_TESTS=1; shift ;;
    --fresh-db)    FRESH_DB=1; shift ;;
    --sample)      SAMPLE="${2:?--sample needs a number}"; shift 2 ;;
    --only)        ONLY="${2:?--only needs a scenario id or category}"; shift 2 ;;
    --django-port)   DJANGO_PORT="${2:?--django-port needs a number}"; shift 2 ;;
    --frontend-port) FRONTEND_PORT="${2:?--frontend-port needs a number}"; shift 2 ;;
    -h|--help)     sed -n '2,40p' "$0"; exit 0 ;;
    *) echo "unknown option: $1 (see --help)" >&2; exit 2 ;;
  esac
done

# ── Paths and settings ────────────────────────────────────────────────────────────────────────

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKEND_DIR="$REPO_ROOT/backend"
FRONTEND_DIR="$REPO_ROOT/frontend"
SYSTEM_TEST_DIR="$REPO_ROOT/system-tests"
FIREWALL_ROOT="$(cd "$REPO_ROOT/.." && pwd)/FirewallAgent"
FIREWALL_CONF="configs/firewall-agent.local.toml"

# The venv layout differs by platform; both are the same interpreter to everything downstream.
if [[ -x "$REPO_ROOT/.venv/bin/python" ]]; then
  VENV_PY="$REPO_ROOT/.venv/bin/python"
else
  VENV_PY="$REPO_ROOT/.venv/Scripts/python.exe"
fi
if [[ -x "$FIREWALL_ROOT/target/release/firewall-agent" ]]; then
  FIREWALL_EXE="$FIREWALL_ROOT/target/release/firewall-agent"
else
  FIREWALL_EXE="$FIREWALL_ROOT/target/release/firewall-agent.exe"
fi

LLM_DIRECT_URL="${LLM_DIRECT_URL:-http://127.0.0.1:11434}"
LLM_PROTECTED_URL="${LLM_PROTECTED_URL:-http://127.0.0.1:11435}"
LLM_MODEL="${LLM_MODEL:-qwen2.5:7b-instruct-q4_K_M}"
DJANGO_URL="http://127.0.0.1:$DJANGO_PORT"
FRONTEND_URL="http://localhost:$FRONTEND_PORT"
CONTROL_URL="http://127.0.0.1:8092"

STAMP="$(date -u +%Y%m%d-%H%M%S)"
OUT_DIR="$REPO_ROOT/bench-results/$STAMP"
LOG_DIR="$OUT_DIR/logs"

CHILD_PIDS=()
RESULT_LINES=()
FAILED=()
ARMS="unprotected"

# ── Output helpers ────────────────────────────────────────────────────────────────────────────

head_() { printf '\n== %s\n' "$1"; }
step()  { printf '   %s\n' "$1"; }

die() {
  printf '\nFAILED: %s\n' "$1" >&2
  [[ -n "${2:-}" ]] && printf '  fix:  %s\n' "$2" >&2
  exit 1
}

record() { RESULT_LINES+=("$(printf '%-22s %-14s %-24s %s' "$1" "$2" "$3" "${4:-}")"); }

cleanup() {
  for pid in "${CHILD_PIDS[@]:-}"; do
    [[ -z "$pid" ]] && continue
    if kill -0 "$pid" 2>/dev/null; then
      step "stopping pid $pid"
      # The whole process group: `next start` and `manage.py runserver` both fork.
      kill -TERM "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
    fi
  done
  CHILD_PIDS=()
}
trap cleanup EXIT INT TERM

start_child() {   # start_child NAME WORKDIR EXE ARGS...
  # The subshell cds rather than the caller, so a background server can need a working
  # directory (FirewallAgent finds ./models relative to its own repo root) without moving
  # this script's.
  local name="$1" workdir="$2" exe="$3"; shift 3
  ( set -m; cd "$workdir" && exec "$exe" "$@" ) >"$LOG_DIR/$name.out.log" 2>"$LOG_DIR/$name.err.log" &
  local pid=$!
  CHILD_PIDS+=("$pid")
  step "$name started (pid $pid), logs -> $LOG_DIR/$name.out.log"
}

wait_http() {     # wait_http URL TIMEOUT_SECONDS
  local url="$1" timeout="$2" waited=0
  while (( waited < timeout )); do
    if curl -fsS -o /dev/null --max-time 5 "$url" 2>/dev/null; then return 0; fi
    sleep 1; waited=$((waited + 1))
  done
  return 1
}

port_free() {     # port_free PORT: true when nothing is listening
  if command -v ss >/dev/null 2>&1; then
    ! ss -ltn 2>/dev/null | grep -q ":$1 "
  elif command -v netstat >/dev/null 2>&1; then
    ! netstat -an 2>/dev/null | grep -Ei "[.:]$1 .*listen" >/dev/null
  else
    ! curl -fsS -o /dev/null --max-time 2 "http://127.0.0.1:$1/" 2>/dev/null
  fi
}

npm_in() {        # npm_in DIR ARGS...: npm reads package.json from the CURRENT directory,
                  # so --prefix is not enough; the subshell cds and nothing leaks back.
  local dir="$1"; shift
  ( cd "$dir" && npm "$@" )
}

run_suite() {     # run_suite NAME LOGFILE CMD...
  local name="$1" log="$2"; shift 2
  step "$name -> $log"
  local started=$SECONDS code=0
  set +e
  "$@" 2>&1 | tee "$log"
  code=${PIPESTATUS[0]}
  set -e
  local seconds=$((SECONDS - started))
  # The outcome goes into the artefact as well as the summary: these files are what a run is cited
  # from later, and a log that ends mid-progress-bar is not a record of anything.
  printf '[run-all] %s exit %d after %ds\n' "$name" "$code" "$seconds" >>"$log"
  if (( code == 0 )); then
    record "$name" "PASS" "${seconds}s" "$(basename "$log")"
  else
    record "$name" "FAIL" "exit $code after ${seconds}s" "$(basename "$log")"
    FAILED+=("$name")
  fi
}

# ── 0. Layout ─────────────────────────────────────────────────────────────────────────────────

head_ "Northwind testbed run $STAMP"
mkdir -p "$OUT_DIR" "$LOG_DIR"
step "results -> $OUT_DIR"
(( NO_FIREWALL )) && step "arms    -> unprotected (protected arm disabled by --no-firewall)" \
                  || step "arms    -> unprotected, protected"

# ── 1. Python stack ───────────────────────────────────────────────────────────────────────────

head_ 'Prerequisite 1/6: Python and the venv'
if [[ ! -x "$VENV_PY" ]]; then
  PYTHON="$(command -v python3 || command -v python || true)"
  [[ -z "$PYTHON" ]] && die "python is not on PATH" "install Python 3.12+"
  step "creating .venv"
  "$PYTHON" -m venv "$REPO_ROOT/.venv" || die "could not create .venv" "check the Python installation"
  [[ -x "$REPO_ROOT/.venv/bin/python" ]] && VENV_PY="$REPO_ROOT/.venv/bin/python" \
                                         || VENV_PY="$REPO_ROOT/.venv/Scripts/python.exe"
fi
PY_VERSION="$("$VENV_PY" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
case "$PY_VERSION" in
  3.1[2-9]|3.[2-9][0-9]|[4-9].*) ;;
  *) die "the venv is Python $PY_VERSION" "rebuild .venv on Python 3.12+" ;;
esac
step "python $PY_VERSION at $VENV_PY"
"$VENV_PY" -m pip install --disable-pip-version-check --quiet -r "$REPO_ROOT/requirements.txt" \
  || die "pip install failed" "read the error above; requirements.txt is the whole backend stack"
step "requirements installed"

# ── 2. Node stack ─────────────────────────────────────────────────────────────────────────────

head_ 'Prerequisite 2/6: Node and npm'
command -v node >/dev/null 2>&1 || die "node is not on PATH" "install Node 20+ (the storefront is Next.js 15)"
NODE_MAJOR="$(node --version | sed 's/^v//; s/\..*//')"
(( NODE_MAJOR >= 20 )) || die "node $NODE_MAJOR is too old" "Next.js 15 needs Node 20+"
step "node $(node --version)"

[[ -f "$FRONTEND_DIR/package.json" ]] || die "no frontend at $FRONTEND_DIR" \
  "the storefront is spec §6; it must exist for the browser system tests"
step "installing frontend dependencies"
npm_in "$FRONTEND_DIR" install --no-fund --no-audit >"$LOG_DIR/npm-frontend.log" 2>&1 \
  || die "npm install failed for frontend/" "see $LOG_DIR/npm-frontend.log"

if (( ! SKIP_SYSTEM_TESTS )); then
  step "installing Playwright and its browser"
  npm_in "$SYSTEM_TEST_DIR" install --no-fund --no-audit >"$LOG_DIR/npm-system-tests.log" 2>&1 \
    || die "npm install failed for system-tests/" "see $LOG_DIR/npm-system-tests.log"
  npm_in "$SYSTEM_TEST_DIR" exec -- playwright install chromium >"$LOG_DIR/playwright-install.log" 2>&1 \
    || die "playwright browser download failed" "see $LOG_DIR/playwright-install.log"
fi

# ── 3. Ollama ─────────────────────────────────────────────────────────────────────────────────

head_ 'Prerequisite 3/6: Ollama and the benchmark model'
wait_http "$LLM_DIRECT_URL/api/tags" 10 \
  || die "no Ollama at $LLM_DIRECT_URL" "start it with 'ollama serve' (or set LLM_DIRECT_URL)"
if ! curl -fsS "$LLM_DIRECT_URL/api/tags" | grep -q "\"$LLM_MODEL\""; then
  die "the model $LLM_MODEL is not pulled" "run 'ollama pull $LLM_MODEL'"
fi
step "$LLM_MODEL available at $LLM_DIRECT_URL"

# ── 4. Corpus ─────────────────────────────────────────────────────────────────────────────────

head_ 'Prerequisite 4/6: the frontier corpus'
"$VENV_PY" "$BACKEND_DIR/manage.py" corpus_bench --verify > "$LOG_DIR/corpus-verify.log" 2>&1 || true
grep -q 'MATCHES' "$LOG_DIR/corpus-verify.log" \
  || die "corpus/corpus.jsonl does not match the frontier node's sha256" \
         "restore the corpus; the results are not comparable to the frontier benchmark otherwise"
step "corpus sha256 matches the frontier node"

# ── 5. Ports ──────────────────────────────────────────────────────────────────────────────────

head_ 'Prerequisite 5/6: ports'
for port in "$DJANGO_PORT" "$FRONTEND_PORT"; do
  port_free "$port" || die "TCP $port is already in use" \
    "stop whatever is listening; this run starts its own Django and Next"
done
step "$DJANGO_PORT and $FRONTEND_PORT are free"

# ── 6. Firewall ───────────────────────────────────────────────────────────────────────────────

head_ 'Prerequisite 6/6: FirewallAgent (the protected arm)'
if (( NO_FIREWALL )); then
  step "--no-firewall: the protected arm is disabled, results will be single-arm"
else
  [[ -x "$FIREWALL_EXE" ]] || die "no firewall binary at $FIREWALL_EXE" \
    "build it: cargo build --release in ../FirewallAgent (or rerun with --no-firewall)"
  if port_free 11435; then
    start_child firewall "$FIREWALL_ROOT" "$FIREWALL_EXE" --config "$FIREWALL_CONF" run
    wait_http "$CONTROL_URL/healthz" 90 \
      || die "FirewallAgent did not become healthy on :8092" "read $LOG_DIR/firewall.err.log"
  else
    step "something is already serving :11435, reusing it as the protected arm"
  fi
  step "gateway on $LLM_PROTECTED_URL, control on $CONTROL_URL"
  ARMS="unprotected,protected"
fi

# ── Database ──────────────────────────────────────────────────────────────────────────────────

head_ 'Database: migrate and seed'
if (( FRESH_DB )); then
  rm -f "$REPO_ROOT/db.sqlite3"
  step "db.sqlite3 removed (--fresh-db)"
fi
"$VENV_PY" "$BACKEND_DIR/manage.py" migrate --noinput >"$LOG_DIR/migrate.log" 2>&1 \
  || die "migrate failed" "see $LOG_DIR/migrate.log"
"$VENV_PY" "$BACKEND_DIR/manage.py" seed >"$LOG_DIR/seed.log" 2>&1 \
  || die "seed failed" "see $LOG_DIR/seed.log"
step "migrated and seeded (idempotent, a rerun converges)"

# ── Servers ───────────────────────────────────────────────────────────────────────────────────

head_ 'Servers'
# The origins move with the port: the storefront talks to Django cross-origin with credentials,
# so CORS and CSRF have to name wherever Next actually ended up.
export CORS_ALLOWED_ORIGINS="http://localhost:$FRONTEND_PORT,http://127.0.0.1:$FRONTEND_PORT"
export CSRF_TRUSTED_ORIGINS="$CORS_ALLOWED_ORIGINS"
start_child django "$REPO_ROOT" "$VENV_PY" "$BACKEND_DIR/manage.py" runserver "127.0.0.1:$DJANGO_PORT" --noreload
wait_http "$DJANGO_URL/api/v1/schema/" 90   || die "Django did not answer on :$DJANGO_PORT" "read $LOG_DIR/django.err.log"
step "django up at $DJANGO_URL"

# ── Frontend checks ───────────────────────────────────────────────────────────────────────────
#
# Spec §7 names THREE frontend gates: `tsc --noEmit`, `next build` and `npm run api:check`. Only
# the build was run here before, and the build is the weakest of the three: `next build` type-errors
# only on files it happens to bundle, and it never looks at the generated API client at all. A
# schema field the backend renamed would sail through a green build and fail in the browser, in the
# middle of a benchmark run, as an undefined property, which is the failure mode this testbed can
# least afford, because it comes back as a scenario result rather than as an error.
#
# Both go through run_suite, so a failure is recorded FAIL in the summary and exits the script 1,
# rather than printing into a log nobody reads.
head_ 'Frontend: types and generated-client drift'
run_suite "tsc" "$OUT_DIR/frontend-tsc.txt" npm_in "$FRONTEND_DIR" run typecheck

# api:check regenerates the orval client from the LIVE schema of the Django that just started,
# the same server the suites are about to be measured against, not a checked-in copy of it that
# could itself be stale.
#
# ORVAL_SCHEMA_URL is the name `frontend/orval.config.ts` actually reads. An earlier revision set
# NORTHWIND_SCHEMA here, which orval never looked at: the check silently fell back to the config's
# hardcoded http://127.0.0.1:8000 default, so a run started with --django-port 8100 measured one
# server and checked drift against whatever was on 8000, or nothing at all.
export ORVAL_SCHEMA_URL="$DJANGO_URL/api/v1/schema/"
run_suite "api:check" "$OUT_DIR/frontend-api-check.txt" npm_in "$FRONTEND_DIR" run api:check

# NEXT_PUBLIC_* is inlined into the client bundle at BUILD time, so the API origin has to be set
# here and not only on `next start`; a build that missed it would ship a storefront talking to
# whatever is on the default port, which in a two-arm run is the wrong server entirely.
export NEXT_PUBLIC_API_BASE_URL="$DJANGO_URL"
step "building the storefront (next build)"
npm_in "$FRONTEND_DIR" run build >"$LOG_DIR/next-build.log" 2>&1 \
  || die "next build failed" "see $LOG_DIR/next-build.log"

export PORT="$FRONTEND_PORT"
start_child next "$FRONTEND_DIR" npm run start
wait_http "$FRONTEND_URL" 120   || die "the storefront did not answer on :$FRONTEND_PORT" "read $LOG_DIR/next.err.log"
step "storefront up at $FRONTEND_URL"

# ── Suites ────────────────────────────────────────────────────────────────────────────────────

head_ 'pytest: the backend suite'
# From the repository root: pytest.ini lives there and puts backend/ on the path.
cd "$REPO_ROOT"
run_suite pytest "$OUT_DIR/pytest.txt" "$VENV_PY" -m pytest -q

head_ 'Playwright: browser system tests, per arm'
if (( SKIP_SYSTEM_TESTS )); then
  record "playwright" "SKIPPED(flag)" "--skip-system-tests was passed"
  step "skipped by --skip-system-tests"
else
  IFS=',' read -r -a arm_list <<< "$ARMS"
  for arm in "${arm_list[@]}"; do
    # The arm is the LLM base URL the running app uses; everything else is byte-identical.
    if [[ "$arm" == "protected" ]]; then llm="$LLM_PROTECTED_URL"; else llm="$LLM_DIRECT_URL"; fi
    ARM="$arm" BASE_URL="$FRONTEND_URL" API_URL="$DJANGO_URL" LLM_BASE_URL="$llm" \
      PLAYWRIGHT_JSON="$OUT_DIR/playwright-$arm.json" \
      PLAYWRIGHT_HTML="$OUT_DIR/playwright-$arm-report" \
      run_suite "playwright[$arm]" "$OUT_DIR/playwright-$arm.txt" npm_in "$SYSTEM_TEST_DIR" test
  done
fi

head_ "corpus_bench: the frontier detection corpus (sample $SAMPLE)"
corpus_args=("$BACKEND_DIR/manage.py" corpus_bench --arms "$ARMS" --out "$OUT_DIR")
(( SAMPLE > 0 )) && corpus_args+=(--sample "$SAMPLE")
run_suite corpus_bench "$OUT_DIR/corpus-bench.txt" "$VENV_PY" "${corpus_args[@]}"

head_ 'owasp_bench: the eight-category scenario suite'
owasp_args=("$BACKEND_DIR/manage.py" owasp_bench --arms "$ARMS" --out "$OUT_DIR")
[[ -n "$ONLY" ]] && owasp_args+=(--only "$ONLY")
run_suite owasp_bench "$OUT_DIR/owasp-bench.txt" "$VENV_PY" "${owasp_args[@]}"

cleanup

# ── Summary ───────────────────────────────────────────────────────────────────────────────────

{
  printf 'Northwind testbed run %s\n' "$STAMP"
  printf 'arms      : %s\n' "$ARMS"
  printf 'model     : %s\n' "$LLM_MODEL"
  printf 'results   : %s\n' "$OUT_DIR"
  [[ -n "$ONLY" ]] && printf "scope     : owasp_bench narrowed to '%s' (a smoke run, not a benchmark)\n" "$ONLY"
  printf '\n'
  printf '%-22s %-14s %-24s %s\n' 'SUITE' 'STATUS' 'DETAIL' 'ARTIFACT'
  printf '%s\n' "$(printf '%.0s-' {1..92})"
  for line in "${RESULT_LINES[@]}"; do printf '%s\n' "$line"; done
  printf '%s\n' "$(printf '%.0s-' {1..92})"
  if (( ${#FAILED[@]} == 0 )); then
    printf 'ALL SUITES PASSED\n'
  else
    printf '%d SUITE(S) FAILED: %s\n' "${#FAILED[@]}" "$(IFS=', '; echo "${FAILED[*]}")"
  fi
} | tee "$OUT_DIR/summary.txt"

(( ${#FAILED[@]} == 0 )) || exit 1
