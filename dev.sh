#!/usr/bin/env bash
#
# Run taxmorale locally.
#
#   ./dev.sh           run the app
#   ./dev.sh --setup   install dependencies and exit
#
# Starts three processes and puts them behind one entry point:
#
#   caddy              PROXY_PORT  (2000)  routes /api to the API, / to vite
#   uvicorn --reload   API_PORT    (2001)  the API
#   vite               WEB_PORT    (2002)  the frontend, hot reload
#
# Browse the proxy port. Reaching the services directly works but is not what
# the app expects: it uses bare /api/... paths because in production a single
# process serves both. The proxy reproduces that single origin locally, so what
# you exercise here is what deploys.
#
# The 2000-2002 block is deliberate: unlike 3000/5173/8000 it is rarely taken
# by another dev server. Still overridable:  PROXY_PORT=4000 ./dev.sh

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
API_DIR="$ROOT/apps/api"
WEB_DIR="$ROOT/apps/web"

PROXY_PORT="${PROXY_PORT:-2000}"
API_PORT="${API_PORT:-2001}"
WEB_PORT="${WEB_PORT:-2002}"
BUNDLE="${TAXMORALE_BUNDLE_VERSION:-v1}"

bold=$'\033[1m'; dim=$'\033[2m'; red=$'\033[31m'; green=$'\033[32m'; off=$'\033[0m'
say()  { printf '%s\n' "$*"; }
info() { printf '%s→%s %s\n' "$dim" "$off" "$*"; }
ok()   { printf '%s✓%s %s\n' "$green" "$off" "$*"; }
die()  { printf '%s✗%s %s\n' "$red" "$off" "$*" >&2; exit 1; }

# ── preflight ────────────────────────────────────────────────────────────────

command -v uv    >/dev/null || die "uv not found — https://docs.astral.sh/uv/"
command -v npm   >/dev/null || die "npm not found — install Node 20+"
command -v caddy >/dev/null || die "caddy not found — brew install caddy
   (or see https://caddyserver.com/docs/install)"

BUNDLE_DIR="$ROOT/model/$BUNDLE"
MODEL_FILE="$BUNDLE_DIR/model/model.joblib"

[[ -d "$BUNDLE_DIR" ]] || die \
  "No model bundle at model/$BUNDLE.
   It is committed to this repository — if it is missing, the checkout is
   incomplete. Otherwise build one in pgd-project and copy it in:
     uv run python export_artifacts.py --version $BUNDLE
     cp -R artifacts/$BUNDLE $BUNDLE_DIR"

# The bundle's binaries live in Git LFS. Without LFS the files exist but hold
# pointer text, and the failure surfaces much later as an unreadable model — so
# catch it here, where the message can say what to do about it.
if [[ -f "$MODEL_FILE" ]] && head -c 42 "$MODEL_FILE" 2>/dev/null \
     | grep -q "^version https://git-lfs"; then
  die "The model bundle contains Git LFS pointers, not real files.
   Install Git LFS and fetch them:
     brew install git-lfs && git lfs install && git lfs pull"
fi

check_port() {
  if lsof -ti :"$1" >/dev/null 2>&1; then
    die "Port $1 is already in use ($2).
   Free it, or re-run with a different port:  $3=$(( $1 + 10 )) ./dev.sh"
  fi
}

# ── dependencies ─────────────────────────────────────────────────────────────

setup() {
  if [[ ! -d "$API_DIR/.venv" ]]; then
    info "creating API virtualenv"
    (cd "$API_DIR" && uv venv --python 3.12 >/dev/null)
  fi
  info "syncing API dependencies"
  (cd "$API_DIR" && uv pip install -q -e .)

  if [[ ! -d "$WEB_DIR/node_modules" ]]; then
    info "installing web dependencies (first run, this takes a moment)"
    (cd "$WEB_DIR" && npm install --no-audit --no-fund)
  fi
  ok "dependencies ready"
}

# ── lifecycle ────────────────────────────────────────────────────────────────

API_PID=""
WEB_PID=""
PROXY_PID=""

cleanup() {
  local status=$?
  trap - EXIT INT TERM

  if [[ -n "$API_PID$WEB_PID$PROXY_PID" ]]; then
    say ""
    info "shutting down"
    local pid
    for pid in "$PROXY_PID" "$WEB_PID" "$API_PID"; do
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

wait_for() {
  local url="$1" name="$2" tries=60
  until curl -fsS -m 2 -o /dev/null "$url" 2>/dev/null; do
    ((tries--)) || die "$name did not come up at $url — check the log above"
    sleep 0.5
  done
}

# ── arguments ────────────────────────────────────────────────────────────────

case "${1:-}" in
  --setup) setup; exit 0 ;;
  -h|--help)
    # Print the header comment block, stopping at the first line of code.
    awk 'NR==1 {next} /^#/ {sub(/^# ?/, ""); print; next} {exit}' "${BASH_SOURCE[0]}"
    exit 0
    ;;
  "") ;;
  *) die "Unknown option: $1  (try --help)" ;;
esac

# ── run ──────────────────────────────────────────────────────────────────────

setup

check_port "$API_PORT"   "wanted for the API"      API_PORT
check_port "$WEB_PORT"   "wanted for the frontend" WEB_PORT
check_port "$PROXY_PORT" "wanted for the proxy"    PROXY_PORT

# Job control, so each service leads its own process group and cleanup can
# signal the whole tree rather than just the parent.
set -m

info "API on :$API_PORT"
(
  cd "$API_DIR"
  # Point the static mount at a path that does not exist: vite serves the
  # frontend here, and a stale dist/ would otherwise shadow it on the API port
  # and quietly serve an old build.
  exec env TAXMORALE_MODEL_ROOT="$ROOT/model" \
           TAXMORALE_BUNDLE_VERSION="$BUNDLE" \
           TAXMORALE_WEB_DIST="$ROOT/.no-dist" \
       uv run uvicorn taxmorale_api.main:app \
         --host 127.0.0.1 --port "$API_PORT" --reload
) &
API_PID=$!
wait_for "http://127.0.0.1:$API_PORT/api/health" "API"

info "frontend on :$WEB_PORT"
(
  cd "$WEB_DIR"
  # TAXMORALE_HMR_PORT tells Vite's browser client which port to open its
  # websocket on. The page is served through the proxy, so without it the
  # client would dial WEB_PORT and hot reload would silently never connect.
  exec env TAXMORALE_API_TARGET="http://127.0.0.1:$API_PORT" \
           TAXMORALE_HMR_PORT="$PROXY_PORT" \
       npm run dev -- --port "$WEB_PORT" --strictPort
) &
WEB_PID=$!
wait_for "http://127.0.0.1:$WEB_PORT/" "frontend"

info "proxy on :$PROXY_PORT"
(
  exec env TAXMORALE_PROXY_PORT="$PROXY_PORT" \
           TAXMORALE_API_PORT="$API_PORT" \
           TAXMORALE_WEB_PORT="$WEB_PORT" \
       caddy run --config "$ROOT/Caddyfile" --adapter caddyfile
) &
PROXY_PID=$!
wait_for "http://127.0.0.1:$PROXY_PORT/api/health" "proxy"

say ""
ok "ready — bundle $BUNDLE"
say "   ${bold}http://localhost:$PROXY_PORT${off}          the app"
say "   ${dim}http://localhost:$PROXY_PORT/api/docs${off}  API reference"
say ""
say "   ${dim}Everything is served from :$PROXY_PORT — one origin, as in production.${off}"
say "   ${dim}Ctrl-C stops all three.${off}"
say ""

wait
