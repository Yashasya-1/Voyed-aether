#!/usr/bin/env bash
# Prove the single-file Supabase upgrade works from an older release:
#   apply the database of git ref $1 (default v0.3.0), then supabase_upgrade_to_v0_4_6.sql twice,
#   then run every RLS suite. Usage: ./scripts/verify-upgrade.sh [git-ref]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REF="${1:-v0.3.0}"
PGBIN="${PGBIN:-$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -1)}"
DATA="$(mktemp -d)"; OLD="$(mktemp -d)"; PORT="${PGPORT_TEST:-55433}"
RUNAS=()
cleanup() { "${RUNAS[@]}" "$PGBIN/pg_ctl" -D "$DATA" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$DATA" "$OLD"; }
trap cleanup EXIT
if [[ $(id -u) -eq 0 ]]; then chown -R postgres "$DATA"; RUNAS=(sudo -u postgres); fi
"${RUNAS[@]}" "$PGBIN/initdb" -D "$DATA" -U postgres -A trust >/dev/null
"${RUNAS[@]}" "$PGBIN/pg_ctl" -D "$DATA" -o "-p $PORT -k /tmp" -l "$DATA/log" -w start >/dev/null
export DATABASE_URL="postgresql://postgres@localhost:$PORT/postgres"
export PGOPTIONS="-c client_min_messages=warning"
git -C "$ROOT" archive "$REF" database scripts/db-apply.sh | tar -x -C "$OLD"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q -f "$ROOT/database/tests/supabase_stub.sql"
echo "→ applying database of $REF"
"$OLD/scripts/db-apply.sh" >/dev/null
for i in 1 2; do echo "→ upgrade pass $i"; psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q -f "$ROOT/database/supabase_upgrade_to_v0_4_6.sql" >/dev/null; done
unset PGOPTIONS
for t in rls_tests rls_tests_phase2 rls_tests_phase3 rls_tests_phase4 rls_tests_phase45; do
  out="$(psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$ROOT/database/tests/$t.sql" 2>&1)" || { echo "$out" | tail -20; echo "suite $t failed"; exit 1; }
  echo "$out" | grep -E "tests passed"
done
echo "Upgrade from $REF verified."
