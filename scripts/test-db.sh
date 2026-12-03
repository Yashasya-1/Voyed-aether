#!/usr/bin/env bash
# Spin up a throwaway local PostgreSQL+PostGIS cluster, apply the Supabase test
# stub, all migrations, policies and seeds, then run the RLS acceptance tests.
# Requires: PostgreSQL 15+ server binaries and PostGIS 3 installed locally.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PGBIN="${PGBIN:-$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -1)}"
DATA="$(mktemp -d)"; PORT="${PGPORT_TEST:-55432}"
cleanup() { "${RUNAS[@]}" "$PGBIN/pg_ctl" -D "$DATA" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$DATA"; }
RUNAS=()
trap cleanup EXIT
if [[ $(id -u) -eq 0 ]]; then chown -R postgres "$DATA"; RUNAS=(sudo -u postgres); fi
"${RUNAS[@]}" "$PGBIN/initdb" -D "$DATA" -U postgres -A trust >/dev/null
"${RUNAS[@]}" "$PGBIN/pg_ctl" -D "$DATA" -o "-p $PORT -k /tmp" -l "$DATA/log" -w start >/dev/null
export DATABASE_URL="postgresql://postgres@localhost:$PORT/postgres"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q -f "$ROOT/database/tests/supabase_stub.sql"
"$ROOT/scripts/db-apply.sh"
echo "→ running RLS acceptance tests"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$ROOT/database/tests/rls_tests.sql"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$ROOT/database/tests/rls_tests_phase2.sql"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$ROOT/database/tests/rls_tests_phase3.sql"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$ROOT/database/tests/rls_tests_phase4.sql"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$ROOT/database/tests/rls_tests_phase45.sql"
echo "→ re-applying migrations to prove idempotency"
"$ROOT/scripts/db-apply.sh" >/dev/null && echo "Idempotent re-apply: OK"
