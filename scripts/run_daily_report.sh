#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source venv/bin/activate
export PYTHONPATH="src"
python3 -m logsentry.cli report --date "$(date -d 'yesterday' +%F)"
