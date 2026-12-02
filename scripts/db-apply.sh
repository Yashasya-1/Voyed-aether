#!/usr/bin/env bash
# Apply Voyed Aether migrations, policies and (optionally) seeds to a Postgres
# database. Works against Supabase (use the *direct* or session-pooler
# connection string from Project Settings → Database) or a local Postgres.
#
#   DATABASE_URL=postgresql://... ./scripts/db-apply.sh            # migrations + policies + reference seed
#   DATABASE_URL=postgresql://... ./scripts/db-apply.sh --dev-seed # also apply DEV-ONLY fixtures
set -euo pipefail
: "${DATABASE_URL:?Set DATABASE_URL to the target Postgres connection string}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PGOPTIONS="${PGOPTIONS:-} -c client_min_messages=warning"
PSQL=(psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q)

for f in "$ROOT"/database/migrations/*.sql; do echo "→ migration  $(basename "$f")"; "${PSQL[@]}" -f "$f"; done
for f in "$ROOT"/database/policies/*.sql;   do echo "→ policies   $(basename "$f")"; "${PSQL[@]}" -f "$f"; done
echo "→ seed       0001_reference_catalogue.sql"; "${PSQL[@]}" -f "$ROOT/database/seeds/0001_reference_catalogue.sql"
if [[ "${1:-}" == "--dev-seed" ]]; then
  echo "→ DEV seed   0900_dev_only_organisations.sql (development data)"
  "${PSQL[@]}" -f "$ROOT/database/seeds/0900_dev_only_organisations.sql"
fi
echo "Database is up to date."
