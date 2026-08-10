#!/usr/bin/env bash
#
# Run taxmorale locally.
#
#   ./dev.sh           two servers, hot reload — use this while developing
#   ./dev.sh --prod    one server, exactly as the container runs it
#   ./dev.sh --setup   install dependencies and exit
#
# Dev mode runs uvicorn with --reload on API_PORT and Vite on WEB_PORT. Vite
# proxies /api to uvicorn (see apps/web/vite.config.js), so the browser talks to
# one origin and the app's bare /api/... paths work unchanged — same as
# production, where a single uvicorn process serves both.
#
# Prod mode builds the frontend and lets uvicorn serve it, which is what the
# image does. Use it to check anything routing-related before deploying: SPA
# deep links, asset paths, the static mount.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
API_DIR="$ROOT/apps/api"
WEB_DIR="$ROOT/apps/web"

API_PORT="${API_PORT:-8000}"
WEB_PORT="${WEB_PORT:-5173}"
BUNDLE="${TAXMORALE_BUNDLE_VERSION:-v1}"

bold=$'\033[1m'; dim=$'\033[2m'; red=$'\033[31m'; green=$'\033[32m'; off=$'\033[0m'
say()  { printf '%s\n' "$*"; }
info() { printf '%s→%s %s\n' "$dim" "$off" "$*"; }
ok()   { printf '%s✓%s %s\n' "$green" "$off" "$*"; }
die()  { printf '%s✗%s %s\n' "$red" "$off" "$*" >&2; exit 1; }

# ── preflight ────────────────────────────────────────────────────────────────

command -v uv >/dev/null   || die "uv not found — https://docs.astral.sh/uv/"
command -v npm >/dev/null  || die "npm not found — install Node 20+"

[[ -d "$ROOT/model/$BUNDLE" ]] || die \
  "No model bundle at model/$BUNDLE.
   Build one in pgd-project and copy it in:
     uv run python export_artifacts.py --version $BUNDLE
     cp -R artifacts/$BUNDLE $ROOT/model/$BUNDLE"

port_busy() { lsof -ti :"$1" >/dev/null 2>&1; }

check_port() {
  if port_busy "$1"; then
    die "Port $1 is already in use ($2).
   Free it, or re-run with a different port:  $3=$(( $1 + 1 )) ./dev.sh"
  fi
}

# ── dependencies ─────────────────────────────────────────────────────────────

setup() {
  if [[ ! -d "$API_DIR/.venv" ]]; then
    info "creating API virtualenv"
    (cd "$API_DIR" && uv venv --python 3.12 >/dev/null)
  fi
  info "syncing API dependencies"
  (cd "$API_DIR" && uv pip install -q -e . )

  if [[ ! -d "$WEB_DIR/node_modules" ]]; then
    info "installing web dependencies (first run, this takes a moment)"
    (cd "$WEB_DIR" && npm install --no-audit --no-fund)
  fi
  ok "dependencies ready"
}

# ── lifecycle ────────────────────────────────────────────────────────────────

API_PID=""
WEB_PID=""

cleanup() {
  local status=$?
  trap - EXIT INT TERM

  if [[ -n "$API_PID$WEB_PID" ]]; then
    say ""
    info "shutting down"
    local pid
    for pid in "$WEB_PID" "$API_PID"; do
      [[ -n "$pid" ]] || continue
      # Negative PID signals the whole process group. uvicorn --reload and vite
      # both spawn children that survive a bare kill on the parent; `set -m`
      # below puts each job in its own group so this reaches them.
      kill -TERM "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
    done
    wait 2>/dev/null || true
  fi

  # Preserve the original status — an unconditional `exit 0` here would mask
  # every failure the script reports.
  exit "$status"
}
trap cleanup EXIT INT TERM

wait_for_api() {
  local tries=60
  until curl -fsS -m 2 "http://127.0.0.1:$API_PORT/api/health" >/dev/null 2>&1; do
    ((tries--)) || die "API did not come up on :$API_PORT — check the log above"
    sleep 0.5
  done
}

# ── modes ────────────────────────────────────────────────────────────────────

case "${1:-}" in
  --setup)
    setup
    exit 0
    ;;

  --prod)
    setup
    check_port "$API_PORT" "needed for the app" API_PORT

    info "building the frontend"
    (cd "$WEB_DIR" && npm run build)

    say ""
    ok "serving app and API together, as the container does"
    say "   ${bold}http://localhost:$API_PORT${off}          the app"
    say "   ${dim}http://localhost:$API_PORT/api/docs${off}  API reference"
    say ""
    cd "$API_DIR"
    exec env TAXMORALE_MODEL_ROOT="$ROOT/model" \
             TAXMORALE_BUNDLE_VERSION="$BUNDLE" \
             TAXMORALE_WEB_DIST="$WEB_DIR/dist" \
         uv run uvicorn taxmorale_api.main:app --host 127.0.0.1 --port "$API_PORT"
    ;;

  "" )
    setup
    check_port "$API_PORT" "wanted for the API" API_PORT
    check_port "$WEB_PORT" "wanted for the web server" WEB_PORT

    # Job control, so each background job leads its own process group and
    # cleanup can signal the whole tree rather than just the parent.
    set -m

    info "starting API on :$API_PORT"
    (
      cd "$API_DIR"
      exec env TAXMORALE_MODEL_ROOT="$ROOT/model" \
               TAXMORALE_BUNDLE_VERSION="$BUNDLE" \
           uv run uvicorn taxmorale_api.main:app \
             --host 127.0.0.1 --port "$API_PORT" --reload
    ) &
    API_PID=$!

    wait_for_api

    info "starting web server on :$WEB_PORT"
    (
      cd "$WEB_DIR"
      # Tell Vite where the API actually is — its config defaults to :8000,
      # which is wrong whenever API_PORT has been overridden.
      exec env TAXMORALE_API_TARGET="http://127.0.0.1:$API_PORT" \
           npm run dev -- --port "$WEB_PORT" --strictPort
    ) &
    WEB_PID=$!

    set +m

    say ""
    ok "ready — bundle $BUNDLE"
    say "   ${bold}http://localhost:$WEB_PORT${off}          the app, with hot reload"
    say "   ${dim}http://localhost:$API_PORT/api/docs${off}  API reference"
    say ""
    say "   ${dim}Browse the app on :$WEB_PORT, not :$API_PORT — Vite proxies /api across.${off}"
    say "   ${dim}Ctrl-C stops both.${off}"
    say ""

    wait
    ;;

  -h|--help)
    # Print the header comment block, stopping at the first line of code.
    awk 'NR==1 {next} /^#/ {sub(/^# ?/, ""); print; next} {exit}' "${BASH_SOURCE[0]}"
    exit 0
    ;;

  *)
    die "Unknown option: $1  (try --help)"
    ;;
esac
