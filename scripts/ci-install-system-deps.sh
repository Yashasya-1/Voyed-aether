#!/usr/bin/env bash
# Install PostgreSQL 16 + PostGIS 3 server binaries (used by the RLS/API test harness) and ecCodes on a GitHub runner.
# Robust to a broken third-party apt source on the runner image (apt-get update then exits 100 before installing).
set -uxo pipefail
sudo apt-get update -q || echo "::warning::apt-get update reported errors (a runner apt source may be broken); continuing"
if ! apt-cache show postgresql-16-postgis-3 >/dev/null 2>&1; then
  echo "postgresql-16-postgis-3 not in the configured repositories; adding the official PostgreSQL (PGDG) repository"
  sudo apt-get install -y -q postgresql-common || true
  sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y || true
  sudo apt-get update -q || true
fi
sudo apt-get install -y -q --no-install-recommends libeccodes-dev postgresql-16 postgresql-16-postgis-3
ls /usr/lib/postgresql/*/bin/initdb
