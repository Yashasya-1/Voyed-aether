#!/usr/bin/env bash
# Full-stack end-to-end run on one machine, no external services required:
#   fake Supabase Auth/REST (test double) :54321 → FastAPI :8000 → Next.js :3000
# Requires: Python venv with services/api/requirements-dev.txt installed, Node 20+, apps/web dependencies.
# Optional: CHROME_PATH=/path/to/chrome to also run the headless-browser UI check.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PYTHON:-python3}"
export E2E_JWT_SECRET="e2e-$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')"
PIDS=()
PGDATA_E2E=""
cleanup() { for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null || true; done; pkill -f next-server 2>/dev/null || true;
            [[ -n "$PGDATA_E2E" ]] && "$PY" "$ROOT/tests/pgrest_shim/pgcluster.py" stop "$PGDATA_E2E" || true; }
trap cleanup EXIT

# Phase 3: real PostgreSQL+PostGIS (all migrations + RLS) behind the PostgREST shim, when server binaries exist.
if ls /usr/lib/postgresql/*/bin/initdb >/dev/null 2>&1; then
  OUT="$("$PY" "$ROOT/tests/pgrest_shim/pgcluster.py" start 55460 "$ROOT/tests/e2e/e2e_seed.sql")"
  export E2E_DATABASE_URL="$(echo "$OUT" | sed -n 1p)"; PGDATA_E2E="$(echo "$OUT" | sed -n 2p)"
  echo "→ real database for Phase 3 checks: $E2E_DATABASE_URL"
fi

(cd "$ROOT/tests/e2e" && "$PY" -m uvicorn fake_supabase:app --port 54321 --log-level warning) & PIDS+=($!)
# The e2e checks verify honest behaviour when scientific providers are UNREACHABLE (explicit 503s, no placeholder data,
# failed jobs without results). Make that deterministic everywhere — including GitHub runners, which have internet
# access — by routing the API's outbound traffic to a closed local port. Local test services stay reachable (NO_PROXY).
# Set E2E_LIVE_UPSTREAMS=1 to let the API reach real providers instead (some "unavailable" checks will then fail).
BLOCK=()
if [[ "${E2E_LIVE_UPSTREAMS:-0}" != "1" ]]; then
  BLOCK=(env HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9 ALL_PROXY=http://127.0.0.1:9
         http_proxy=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9 all_proxy=http://127.0.0.1:9
         NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost GDAL_HTTP_PROXY=127.0.0.1:9)
fi
(cd "$ROOT/services/api" && "${BLOCK[@]}" SUPABASE_URL=http://127.0.0.1:54321 SUPABASE_ANON_KEY=e2e-anon-key SUPABASE_JWT_SECRET="$E2E_JWT_SECRET" \
  SUPABASE_SERVICE_ROLE_KEY=e2e-service-key CORS_ORIGINS=http://127.0.0.1:3000 UPSTREAM_RETRIES=1 UPSTREAM_TIMEOUT_SECONDS=5 \
  "$PY" -m uvicorn app.main:app --port 8000 --log-level warning) & PIDS+=($!)
cd "$ROOT/apps/web"
NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_SUPABASE_URL=http://127.0.0.1:54321 NEXT_PUBLIC_SUPABASE_ANON_KEY=e2e-anon-key npx next build
AETHER_API_URL=http://127.0.0.1:8000 SITE_URL=http://127.0.0.1:3000 npx next start -p 3000 & PIDS+=($!)
for i in $(seq 1 30); do curl -sf http://127.0.0.1:3000/login >/dev/null && break; sleep 1; done
"$PY" "$ROOT/tests/e2e/run_e2e.py"
if [[ -n "${CHROME_PATH:-}" ]]; then
  (cd "$ROOT/tests/e2e" && npm install --no-audit --no-fund >/dev/null && mkdir -p "$ROOT/docs/screenshots" && node ui_check.mjs "$ROOT/docs/screenshots")
  if [[ -f "$ROOT/tests/e2e/.e2e_asset_id" ]]; then
    (cd "$ROOT/tests/e2e" && mkdir -p "$ROOT/docs/phase3/screenshots" && node ui_phase3.mjs "$ROOT/docs/phase3/screenshots" "$ROOT/tests/e2e/.e2e_asset_id")
  fi
  (cd "$ROOT/tests/e2e" && mkdir -p "$ROOT/docs/phase4/screenshots" && node ui_phase4.mjs "$ROOT/docs/phase4/screenshots")
fi
