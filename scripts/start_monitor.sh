#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
PIDFILE="/tmp/logsentry.pid"
mkdir -p logs

if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    echo "LogSentry already running (PID $(cat "$PIDFILE"))."
    exit 1
fi

source venv/bin/activate
nohup python3 main.py >> logs/daemon.log 2>&1 &
echo $! > "$PIDFILE"
echo "LogSentry started (PID $(cat "$PIDFILE"))."
