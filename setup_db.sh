#!/usr/bin/env bash
set -e
read -rsp "Paste your Neon connection string, then press Enter: " DATABASE_URL; echo
export DATABASE_URL
export REDIS_URL='redis://localhost:6379/0'
export JWT_SECRET='temporary-secret-only-for-setup-0123456789'

case "$DATABASE_URL" in
  postgresql://*|postgres://*) ;;
  *) echo "ERROR: must start with postgresql://"; exit 1 ;;
esac
case "$DATABASE_URL" in
  *ep-something*|*user:password@*) echo "ERROR: that is the example text"; exit 1 ;;
esac

pip install -q uv
uv venv --python 3.12 /tmp/venv312
uv pip install -q --python /tmp/venv312/bin/python -r requirements.txt
PY=/tmp/venv312/bin/python

echo "Creating tables..."
$PY -m alembic upgrade head
echo "Loading CVEs (a few minutes, downloads the model first)..."
$PY scripts/ingest_cves.py
echo "Loading project docs..."
$PY scripts/ingest_projects.py
echo "ALL DONE"
