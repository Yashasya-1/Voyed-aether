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
cleanup() { for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null || true; done; pkill -f next-server 2>/dev/null || true; }
trap cleanup EXIT

(cd "$ROOT/tests/e2e" && "$PY" -m uvicorn fake_supabase:app --port 54321 --log-level warning) & PIDS+=($!)
(cd "$ROOT/services/api" && SUPABASE_URL=http://127.0.0.1:54321 SUPABASE_ANON_KEY=e2e-anon-key SUPABASE_JWT_SECRET="$E2E_JWT_SECRET" \
  SUPABASE_SERVICE_ROLE_KEY=e2e-service-key CORS_ORIGINS=http://127.0.0.1:3000 UPSTREAM_RETRIES=1 UPSTREAM_TIMEOUT_SECONDS=5 \
  "$PY" -m uvicorn app.main:app --port 8000 --log-level warning) & PIDS+=($!)
cd "$ROOT/apps/web"
NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_SUPABASE_URL=http://127.0.0.1:54321 NEXT_PUBLIC_SUPABASE_ANON_KEY=e2e-anon-key npx next build
AETHER_API_URL=http://127.0.0.1:8000 SITE_URL=http://127.0.0.1:3000 npx next start -p 3000 & PIDS+=($!)
for i in $(seq 1 30); do curl -sf http://127.0.0.1:3000/login >/dev/null && break; sleep 1; done
"$PY" "$ROOT/tests/e2e/run_e2e.py"
if [[ -n "${CHROME_PATH:-}" ]]; then
  (cd "$ROOT/tests/e2e" && npm install --no-audit --no-fund >/dev/null && mkdir -p "$ROOT/docs/screenshots" && node ui_check.mjs "$ROOT/docs/screenshots")
fi
