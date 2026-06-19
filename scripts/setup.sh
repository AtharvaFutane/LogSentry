#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env from template — edit it with real credentials before starting."
fi

echo "Applying database schema..."
psql "host=${DB_HOST:-localhost} port=${DB_PORT:-5432} dbname=${DB_NAME:-logsentry} user=${DB_USER:-logsentry_user}" \
    -f src/logsentry/db/schema.sql

mkdir -p logs reports

echo "Setup complete."
