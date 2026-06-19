#!/usr/bin/env bash
set -euo pipefail

PIDFILE="/tmp/logsentry.pid"

if [ ! -f "$PIDFILE" ]; then
    echo "No PID file found — is LogSentry running?"
    exit 1
fi

PID=$(cat "$PIDFILE")
if kill -0 "$PID" 2>/dev/null; then
    kill "$PID"
    rm "$PIDFILE"
    echo "LogSentry stopped (PID $PID)."
else
    echo "Process $PID not running — cleaning up stale PID file."
    rm "$PIDFILE"
fi
