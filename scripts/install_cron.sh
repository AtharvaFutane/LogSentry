#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CRON_LINE="0 1 * * * ${SCRIPT_DIR}/run_daily_report.sh >> ${SCRIPT_DIR}/../logs/cron.log 2>&1"

( crontab -l 2>/dev/null | grep -vF "run_daily_report.sh" ; echo "$CRON_LINE" ) | crontab -
echo "Cron job installed: runs daily report at 01:00."
