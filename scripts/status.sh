#!/usr/bin/env bash
set -euo pipefail

PIDFILE="/tmp/logsentry.pid"

if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    echo "LogSentry is running (PID $(cat "$PIDFILE"))."
else
    echo "LogSentry is not running."
fi
