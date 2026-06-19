# Log Analysis & Monitoring System — Full Project Blueprint

## 0. Purpose of This Document

This is a complete, self-contained implementation blueprint for a backend coding agent. It specifies architecture, data models, database schema, parsing logic, file-watching/rotation handling, alerting, reporting, automation scripts, configuration, error handling, and testing — in enough detail that no additional design decisions should be required to build a working, production-quality v1.

**Do not invent scope beyond what's specified here without flagging it.** Where a decision has a stated rationale, keep that rationale — it matters for the project's portfolio/interview value, not just for the code working.

---

## 1. Project Overview

**Name:** LogSentry (working name — agent may keep or suggest an alternative, but update all docs/READMEs consistently if changed)

**What it is:** A real-time log monitoring and analysis system for Linux servers. It tails one or more log files (syslog, Nginx/Apache access logs, or JSON-structured application logs), parses each line into structured data, persists it to PostgreSQL, evaluates alert rules and emails on threshold breaches, and generates daily summary reports (including a chart) — all operated through Bash automation scripts.

**Core engineering problem it solves:** Raw log files are unstructured, rotate/truncate unpredictably, and grow unbounded. This system turns them into queryable, structured, alertable data without ever loading a full file into memory, and without losing data across log rotation or process restarts.

**Explicitly out of scope for v1** (do not build unless later requested): multi-server/distributed log shipping (e.g., agents on remote hosts), a web UI/dashboard, log retention/archival policies, machine-learning-based anomaly detection.

---

## 2. Why Each Design Decision Exists (read before building)

This project is being built as a portfolio piece for backend/Python developer job applications. Every design choice below was made to be **technically correct AND defensible in a technical interview** — not just "good enough to run." Two non-negotiable requirements:

1. **Log rotation must be handled correctly.** Most tutorial-tier log tools fail here. `logrotate` renames the active log file and creates a new empty one at the original path; a naive `tail -f`-style reader keeps reading the *old, renamed* file forever and silently stops seeing new data. This blueprint requires inode-based rotation detection (Section 7.3).
2. **No fabricated performance numbers.** Section 16 (Resume Bullets) must only be filled in with numbers actually measured by the agent/user after building — never invented.

---

## 3. High-Level Architecture

```
                    ┌─────────────────────────────────────────┐
                    │              config.yaml                  │
                    │  (log sources, DB creds, alert rules,      │
                    │   email settings, poll intervals)          │
                    └───────────────────┬─────────────────────┘
                                         │
                                         ▼
┌──────────────┐    ┌──────────────────────────────┐    ┌─────────────────┐
│ Log Files     │    │         LogWatcher            │    │  ParserFactory   │
│ (/var/log/*)  │───▶│  - polls file for new bytes    │───▶│  - SyslogParser  │
│ rotated by    │    │  - tracks inode + byte offset  │    │  - NginxParser   │
│ logrotate     │    │  - detects rotation, reopens    │    │  - JSONParser    │
└──────────────┘    └───────────────┬───────────────┘    └────────┬────────┘
                                     │                              │
                                     │        raw lines             │
                                     └──────────────┬───────────────┘
                                                     ▼
                                          ┌─────────────────────┐
                                          │   LogEntry objects    │
                                          └──────────┬───────────┘
                                                     │
                          ┌──────────────────────────┼──────────────────────────┐
                          ▼                          ▼                          ▼
                ┌──────────────────┐      ┌───────────────────┐      ┌───────────────────┐
                │  LogRepository     │      │   AlertManager      │      │  (buffered batch)   │
                │  batch INSERT to   │      │  evaluates rules     │      │   in-memory queue    │
                │  PostgreSQL        │      │  against recent      │      │   flushed every       │
                │                    │      │  entries; on match    │      │   N entries / N sec   │
                └─────────┬─────────┘      │  → EmailNotifier      │      └───────────────────┘
                          │                └───────────────────┘
                          ▼
                ┌──────────────────┐
                │   PostgreSQL       │
                │  log_entries,      │
                │  log_sources,      │
                │  watch_state,      │
                │  alert_rules,      │
                │  alert_history,    │
                │  daily_reports     │
                └─────────┬─────────┘
                          │
              ┌───────────┴────────────┐
              ▼                        ▼
    ┌───────────────────┐   ┌──────────────────────┐
    │   CLI (search/      │   │   ReportGenerator       │
    │   filter/tail)      │   │  daily summary + chart   │
    │   argparse-based     │   │  (matplotlib), run via    │
    │                      │   │  cron + Bash script        │
    └───────────────────┘   └──────────────────────┘
```

**Process model:** One long-running daemon process (`main.py`) runs the watcher → parser → repository → alert pipeline continuously. The CLI and the report generator are separate, short-lived invocations that connect to the same PostgreSQL database — they do not talk to the daemon directly. This keeps the daemon simple (single responsibility: ingest + alert) and makes the CLI/reporting tools trivially testable in isolation.

---

## 4. Tech Stack & Dependencies

| Component | Choice | Why |
|---|---|---|
| Language | Python 3.11+ | Required by JD; modern syntax (structural pattern matching, improved typing) used where it clarifies code |
| Database | PostgreSQL 14+ | Required by JD; JSONB support used for flexible per-format metadata |
| DB driver | `psycopg2-binary` | Mature, widely used, supports `execute_values` for efficient batch inserts |
| Config | `PyYAML` + `python-dotenv` | YAML for structured config (sources, rules), `.env` for secrets (DB password, SMTP creds) — secrets never live in YAML or git |
| File watching | Polling with `os.stat()` (stdlib only) — **default**. `watchdog` (inotify-based) — **optional stretch**, see 7.3 | Polling is simpler, has zero extra dependencies, and is *easier to explain and defend in an interview*. inotify is lower-latency but adds complexity; only add it after the polling version works and is tested. |
| Charts | `matplotlib` | Required by JD ("basics of matplotlib") |
| Email | stdlib `smtplib` + `email.message` | No extra dependency needed for SMTP |
| Testing | `pytest`, `pytest-mock` | Standard, simple |
| CLI | stdlib `argparse` | No need for Click/Typer at this scope — argparse is enough and shows you don't reach for a dependency you don't need |

`requirements.txt`:
```
psycopg2-binary>=2.9,<3.0
PyYAML>=6.0,<7.0
python-dotenv>=1.0,<2.0
matplotlib>=3.7,<4.0
pytest>=7.4,<8.0
pytest-mock>=3.11,<4.0
watchdog>=3.0,<4.0   # optional, only if implementing the inotify stretch goal
```

**OS target:** Linux (Ubuntu 22.04+ assumed). This is intentional, not a limitation — real log monitoring tools run on Linux servers, and using Linux-specific concepts (inode tracking, `/var/log` permissions, `logrotate` behavior) is part of what makes this project credible for the JD's "Linux commands" requirement.

---

## 5. Directory Structure

```
log-sentry/
├── blueprint.md
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── main.py                          # daemon entrypoint
├── config/
│   ├── config.yaml                  # non-secret config (committed)
│   └── config.example.yaml          # template, same as config.yaml
├── src/
│   └── logsentry/
│       ├── __init__.py
│       ├── config_loader.py         # loads + validates config.yaml + .env
│       ├── models.py                # LogEntry, AlertRule, WatchState dataclasses
│       ├── parsers/
│       │   ├── __init__.py
│       │   ├── base.py              # LogParser ABC
│       │   ├── syslog_parser.py
│       │   ├── nginx_parser.py
│       │   ├── json_parser.py
│       │   └── factory.py           # ParserFactory
│       ├── watcher.py               # LogWatcher: polling + rotation detection
│       ├── db/
│       │   ├── __init__.py
│       │   ├── connection.py        # connection pool setup
│       │   ├── schema.sql           # full DDL
│       │   └── repository.py        # LogRepository (DAO)
│       ├── alerts/
│       │   ├── __init__.py
│       │   ├── manager.py           # AlertManager
│       │   └── notifier.py          # EmailNotifier
│       ├── reports/
│       │   ├── __init__.py
│       │   ├── generator.py         # ReportGenerator
│       │   └── charts.py            # matplotlib chart rendering
│       └── cli.py                   # argparse: search/filter/tail/report commands
├── scripts/
│   ├── setup.sh                     # venv + deps + DB schema init
│   ├── start_monitor.sh             # start daemon (background, PID file)
│   ├── stop_monitor.sh              # stop daemon via PID file
│   ├── status.sh                    # check daemon health
│   ├── run_daily_report.sh          # cron-invoked
│   └── install_cron.sh              # registers crontab entries
├── tests/
│   ├── conftest.py                  # pytest fixtures (test DB, sample configs)
│   ├── test_parsers.py
│   ├── test_watcher.py
│   ├── test_repository.py
│   ├── test_alerts.py
│   └── fixtures/
│       ├── sample_syslog.log
│       ├── sample_nginx_access.log
│       └── sample_json.log
├── logs/                            # local sample logs for dev/testing only
└── reports/                         # generated daily report charts land here
```

---

## 6. Database Schema (PostgreSQL)

Save as `src/logsentry/db/schema.sql` and run once during setup.

```sql
CREATE TABLE log_sources (
    id           SERIAL PRIMARY KEY,
    name         VARCHAR(100) UNIQUE NOT NULL,
    file_path    TEXT NOT NULL,
    format       VARCHAR(50) NOT NULL,        -- 'syslog' | 'nginx_access' | 'json'
    enabled      BOOLEAN NOT NULL DEFAULT TRUE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Tracks where the watcher left off reading each source, including
-- the inode at last read so rotation can be detected on daemon restart too.
CREATE TABLE watch_state (
    source_id    INTEGER PRIMARY KEY REFERENCES log_sources(id) ON DELETE CASCADE,
    inode        BIGINT NOT NULL,
    byte_offset  BIGINT NOT NULL DEFAULT 0,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE log_entries (
    id           BIGSERIAL PRIMARY KEY,
    source_id    INTEGER NOT NULL REFERENCES log_sources(id) ON DELETE CASCADE,
    timestamp    TIMESTAMPTZ NOT NULL,
    severity     VARCHAR(20) NOT NULL,        -- DEBUG|INFO|WARNING|ERROR|CRITICAL
    message      TEXT NOT NULL,
    raw_line     TEXT NOT NULL,
    metadata     JSONB,                       -- format-specific extra fields
    ingested_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Indexing rationale: the overwhelmingly common query pattern is
-- "entries for source X, of severity Y, within time range Z" — so a
-- composite index on (source_id, severity, timestamp) serves that
-- directly. A standalone timestamp index serves time-range-only queries
-- (e.g., daily report generation) without needing the composite index.
CREATE INDEX idx_log_entries_source_severity_ts
    ON log_entries (source_id, severity, timestamp);
CREATE INDEX idx_log_entries_timestamp
    ON log_entries (timestamp);

-- Full text search support for the CLI's keyword search (optional but cheap to add)
CREATE INDEX idx_log_entries_message_trgm
    ON log_entries USING gin (message gin_trgm_ops);
-- Requires: CREATE EXTENSION IF NOT EXISTS pg_trgm;  (run before this index)

CREATE TABLE alert_rules (
    id               SERIAL PRIMARY KEY,
    name             VARCHAR(100) NOT NULL,
    severity         VARCHAR(20) NOT NULL,
    threshold_count  INTEGER NOT NULL,
    window_minutes   INTEGER NOT NULL,
    enabled          BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE alert_history (
    id                BIGSERIAL PRIMARY KEY,
    rule_id           INTEGER NOT NULL REFERENCES alert_rules(id),
    triggered_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    matched_count     INTEGER NOT NULL,
    sample_messages   TEXT[],
    email_sent        BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE daily_reports (
    id                  SERIAL PRIMARY KEY,
    report_date         DATE UNIQUE NOT NULL,
    total_entries        INTEGER NOT NULL,
    severity_breakdown   JSONB NOT NULL,       -- {"ERROR": 12, "INFO": 400, ...}
    top_errors           JSONB,                -- [{"message": "...", "count": 8}, ...]
    chart_path           TEXT,
    generated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

**Be ready to explain in interviews:** why JSONB for `metadata` (schema-flexible per log format without needing a new column or table per format), why a separate `watch_state` table instead of storing offset in a flat file (survives daemon restarts cleanly, queryable, no file-locking concerns), why batch inserts instead of one-row-per-INSERT (see Section 12).

---

## 7. Core Components

### 7.1 `models.py` — Data Classes

```python
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

@dataclass
class LogEntry:
    timestamp: datetime
    severity: str            # DEBUG | INFO | WARNING | ERROR | CRITICAL
    message: str
    raw_line: str
    source_name: str
    metadata: dict = field(default_factory=dict)

@dataclass
class WatchState:
    source_id: int
    inode: int
    byte_offset: int

@dataclass
class AlertRule:
    id: int
    name: str
    severity: str
    threshold_count: int
    window_minutes: int
    enabled: bool = True

@dataclass
class SearchFilters:
    source_name: Optional[str] = None
    severity: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    keyword: Optional[str] = None
    limit: int = 100
```

### 7.2 Parsers — `parsers/`

**`base.py`** — abstract base:
```python
from abc import ABC, abstractmethod
from typing import Optional
from logsentry.models import LogEntry

class LogParser(ABC):
    @abstractmethod
    def parse_line(self, raw_line: str, source_name: str) -> Optional[LogEntry]:
        """Return a LogEntry, or None if the line is malformed/unparseable.
        Must never raise on malformed input — log a warning and return None."""
        ...
```

**`syslog_parser.py`** — handles standard syslog lines, e.g.:
```
Jun 19 14:32:01 hostname sshd[1234]: Failed password for invalid user admin from 192.168.1.5 port 51234 ssh2
```
Regex:
```python
SYSLOG_RE = re.compile(
    r'^(?P<month>\w{3})\s+(?P<day>\d{1,2})\s+(?P<time>\d{2}:\d{2}:\d{2})\s+'
    r'(?P<host>\S+)\s+(?P<process>\S+?)(\[(?P<pid>\d+)\])?:\s+(?P<message>.*)$'
)
```
- Year is not present in syslog by default — assume current year, handle December→January rollover at year boundary (if parsed month is December but `datetime.now()` is January, assume previous year).
- Severity is *not* explicit in standard syslog — derive heuristically from keywords in the message (`fail`, `error`, `denied` → ERROR/WARNING; default INFO) and document this as a known limitation, not a silent assumption.

**`nginx_parser.py`** — handles combined log format, e.g.:
```
192.168.1.1 - - [19/Jun/2026:14:32:01 +0000] "GET /api/users HTTP/1.1" 200 1024 "-" "Mozilla/5.0"
```
Regex:
```python
NGINX_RE = re.compile(
    r'^(?P<ip>\S+) \S+ \S+ \[(?P<timestamp>[^\]]+)\] '
    r'"(?P<method>\S+) (?P<path>\S+) (?P<protocol>[^"]+)" '
    r'(?P<status>\d+) (?P<size>\d+)'
)
```
Severity derivation: `status >= 500` → ERROR, `status >= 400` → WARNING, else INFO. `metadata` stores `{ip, method, path, status, size}`.

**`json_parser.py`** — handles structured app logs, e.g.:
```json
{"timestamp": "2026-06-19T14:32:01Z", "level": "ERROR", "message": "DB connection failed", "service": "api"}
```
Just `json.loads(line)` with a try/except, mapping `level`→severity, remaining fields → `metadata`.

**`factory.py`**:
```python
class ParserFactory:
    _parsers = {
        "syslog": SyslogParser,
        "nginx_access": NginxAccessLogParser,
        "json": JSONLogParser,
    }

    @classmethod
    def get_parser(cls, format_name: str) -> LogParser:
        if format_name not in cls._parsers:
            raise ValueError(f"Unknown log format: {format_name}")
        return cls._parsers[format_name]()
```

### 7.3 `watcher.py` — LogWatcher (the critical component)

This is the piece that differentiates this project from a tutorial-tier "tail a file" script. **Implement exactly this logic:**

```python
import os
import time

class LogWatcher:
    def __init__(self, source, parser, repository, poll_interval=2.0, batch_size=100):
        self.source = source            # log_sources row: id, file_path, name
        self.parser = parser
        self.repository = repository
        self.poll_interval = poll_interval
        self.batch_size = batch_size
        self._fh = None
        self._inode = None
        self._offset = 0

    def start(self):
        state = self.repository.get_state(self.source.id)
        self._inode = state.inode if state else None
        self._offset = state.byte_offset if state else 0
        self._open_file()
        while True:
            self._check_rotation()
            self._read_new_lines()
            time.sleep(self.poll_interval)

    def _open_file(self):
        self._fh = open(self.source.file_path, "r")
        current_inode = os.fstat(self._fh.fileno()).st_ino
        if self._inode is not None and current_inode == self._inode:
            # Resuming on the same file we left off on — seek to saved offset
            self._fh.seek(self._offset)
        else:
            # First run, or the inode changed since we last saved state
            # (e.g., daemon restarted after a rotation) — start from
            # current end of file to avoid re-ingesting old/rotated data,
            # unless this is a brand-new source (offset 0 is correct then).
            if self._offset == 0 and self._inode is None:
                pass  # brand new source: read from start
            else:
                self._fh.seek(0, os.SEEK_END)
            self._offset = self._fh.tell()
        self._inode = current_inode

    def _check_rotation(self):
        """Detect rotation: the inode of the path on disk no longer
        matches the inode of our open file handle. This catches both
        'rename + create new file' (logrotate's default 'create' mode)
        and 'copy + truncate' (logrotate's 'copytruncate' mode, where
        the inode is unchanged but size shrinks — handled separately)."""
        try:
            disk_inode = os.stat(self.source.file_path).st_ino
        except FileNotFoundError:
            return  # file momentarily missing during rotation; retry next poll
        if disk_inode != self._inode:
            self._fh.close()
            self._open_file()
            return
        # copytruncate case: same inode, but file shrank under us
        current_size = os.fstat(self._fh.fileno()).st_size
        if current_size < self._offset:
            self._fh.seek(0)
            self._offset = 0

    def _read_new_lines(self):
        batch = []
        for line in self._fh:
            entry = self.parser.parse_line(line.rstrip("\n"), self.source.name)
            if entry:
                batch.append(entry)
            if len(batch) >= self.batch_size:
                self._flush(batch)
                batch = []
        if batch:
            self._flush(batch)
        self._offset = self._fh.tell()
        self.repository.save_state(self.source.id, self._inode, self._offset)

    def _flush(self, batch):
        self.repository.insert_entries(batch)
```

**Required test for this component (see Section 14):** simulate rotation by renaming the test log file and creating a new one mid-test, assert the watcher correctly switches and doesn't drop or duplicate lines.

**Optional stretch — inotify via `watchdog`:** Only attempt after the polling version is fully working and tested. Replace the `time.sleep` poll loop with a `watchdog.observers.Observer` + `FileSystemEventHandler.on_modified`, but **keep the same rotation-detection logic** (inotify tells you *that* the file changed, not whether it was rotated — you still need the inode check).

### 7.4 `db/repository.py` — LogRepository (DAO pattern)

```python
from psycopg2.extras import execute_values

class LogRepository:
    def __init__(self, conn_pool):
        self.pool = conn_pool

    def insert_entries(self, entries: list[LogEntry]):
        """Batch insert — never insert one row at a time in the hot path."""
        if not entries:
            return
        rows = [
            (e.source_name_to_id(), e.timestamp, e.severity, e.message,
             e.raw_line, json.dumps(e.metadata))
            for e in entries
        ]
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                execute_values(
                    cur,
                    """INSERT INTO log_entries
                       (source_id, timestamp, severity, message, raw_line, metadata)
                       VALUES %s""",
                    rows
                )
            conn.commit()
        finally:
            self.pool.putconn(conn)

    def search(self, filters: SearchFilters) -> list[LogEntry]:
        # Build a parameterized query dynamically from non-None filter fields.
        # NEVER use string formatting/f-strings to build SQL — always use
        # parameterized queries (%s placeholders) to prevent SQL injection,
        # even though this is an internal tool. This is a real interview question.
        ...

    def get_state(self, source_id: int) -> Optional[WatchState]: ...
    def save_state(self, source_id: int, inode: int, offset: int):
        # UPSERT (INSERT ... ON CONFLICT (source_id) DO UPDATE ...)
        ...
```

**Connection pooling:** use `psycopg2.pool.ThreadedConnectionPool` (even in a single-threaded daemon, this gives clean connection reuse and makes the CLI/reporting tools, which connect separately, share the same pattern).

### 7.5 `alerts/manager.py` + `notifier.py`

```python
class AlertManager:
    def __init__(self, rules: list[AlertRule], repository, notifier):
        self.rules = rules
        self.repository = repository
        self.notifier = notifier

    def evaluate_all(self):
        """Call this periodically (e.g., once per poll cycle, or on a
        separate timer) — not on every single ingested line, to avoid
        hammering the DB with count queries."""
        for rule in self.rules:
            if not rule.enabled:
                continue
            count, samples = self.repository.count_recent(
                severity=rule.severity, window_minutes=rule.window_minutes
            )
            if count >= rule.threshold_count:
                self._trigger(rule, count, samples)

    def _trigger(self, rule, count, samples):
        subject = f"[LogSentry Alert] {rule.name}: {count} {rule.severity} events"
        body = self._format_body(rule, count, samples)
        sent = self.notifier.send(subject, body)
        self.repository.record_alert(rule.id, count, samples, sent)
```

```python
import smtplib, ssl
from email.message import EmailMessage

class EmailNotifier:
    def __init__(self, smtp_host, smtp_port, username, password, from_addr, to_addrs):
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.username = username
        self.password = password
        self.from_addr = from_addr
        self.to_addrs = to_addrs

    def send(self, subject: str, body: str) -> bool:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.from_addr
        msg["To"] = ", ".join(self.to_addrs)
        msg.set_content(body)
        try:
            context = ssl.create_default_context()
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                server.starttls(context=context)
                server.login(self.username, self.password)
                server.send_message(msg)
            return True
        except Exception as e:
            logging.error(f"Failed to send alert email: {e}")
            return False
```

**Note for the agent:** never hardcode SMTP credentials. Pull from `.env` via `config_loader.py`. For local testing, mock `EmailNotifier.send` rather than sending real emails (see Section 14).

### 7.6 `reports/generator.py` + `charts.py`

```python
class ReportGenerator:
    def __init__(self, repository):
        self.repository = repository

    def generate_daily_report(self, report_date: date) -> dict:
        total, breakdown, top_errors = self.repository.get_daily_stats(report_date)
        chart_path = render_severity_chart(report_date, breakdown)
        self.repository.save_daily_report(report_date, total, breakdown, top_errors, chart_path)
        return {"total": total, "breakdown": breakdown, "top_errors": top_errors, "chart_path": chart_path}
```

```python
# charts.py
import matplotlib
matplotlib.use("Agg")  # headless — no display server on a server/CLI environment
import matplotlib.pyplot as plt

def render_severity_chart(report_date: date, breakdown: dict) -> str:
    fig, ax = plt.subplots(figsize=(6, 4))
    severities = list(breakdown.keys())
    counts = list(breakdown.values())
    ax.bar(severities, counts)
    ax.set_title(f"Log Severity Breakdown — {report_date}")
    ax.set_ylabel("Count")
    path = f"reports/{report_date}_severity.png"
    fig.savefig(path, dpi=100, bbox_inches="tight")
    plt.close(fig)
    return path
```

`matplotlib.use("Agg")` is required and worth being able to explain: a server/cron environment has no display backend, so the default interactive backend will crash; `Agg` renders straight to a file.

### 7.7 `cli.py`

`argparse` subcommands:
```
python -m logsentry.cli search --severity ERROR --since "2026-06-19 00:00" --limit 50
python -m logsentry.cli tail --source nginx_access
python -m logsentry.cli report --date 2026-06-19
```
Each subcommand maps to a `LogRepository`/`ReportGenerator` call and prints formatted output (plain text table is fine; no need for a TUI library).

---

## 8. Configuration

**`config/config.yaml`** (non-secret, committed to git):
```yaml
sources:
  - name: nginx_access
    path: /var/log/nginx/access.log
    format: nginx_access
  - name: syslog
    path: /var/log/syslog
    format: syslog

watcher:
  poll_interval_seconds: 2
  batch_size: 100

alerts:
  evaluation_interval_seconds: 30
  rules:
    - name: high_error_rate
      severity: ERROR
      threshold_count: 10
      window_minutes: 5

email:
  smtp_host: smtp.gmail.com
  smtp_port: 587
  from_addr: alerts@example.com
  to_addrs:
    - you@example.com
```

**`.env.example`** (committed; real `.env` is gitignored):
```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=logsentry
DB_USER=logsentry_user
DB_PASSWORD=changeme
SMTP_USERNAME=changeme
SMTP_PASSWORD=changeme
```

`config_loader.py` loads `.env` via `python-dotenv`, loads `config.yaml` via `PyYAML`, validates required fields are present, and raises a clear error naming the missing field if not — don't fail with a bare `KeyError`.

---

## 9. Bash Automation Scripts

**`scripts/setup.sh`**:
```bash
#!/usr/bin/env bash
set -euo pipefail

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

echo "Setup complete."
```

**`scripts/start_monitor.sh`**:
```bash
#!/usr/bin/env bash
set -euo pipefail

PIDFILE="/tmp/logsentry.pid"

if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    echo "LogSentry already running (PID $(cat "$PIDFILE"))."
    exit 1
fi

source venv/bin/activate
nohup python3 main.py >> logs/daemon.log 2>&1 &
echo $! > "$PIDFILE"
echo "LogSentry started (PID $(cat "$PIDFILE"))."
```

**`scripts/stop_monitor.sh`**:
```bash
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
```

**`scripts/status.sh`**:
```bash
#!/usr/bin/env bash
set -euo pipefail

PIDFILE="/tmp/logsentry.pid"

if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    echo "LogSentry is running (PID $(cat "$PIDFILE"))."
else
    echo "LogSentry is not running."
fi
```

**`scripts/run_daily_report.sh`** (invoked by cron):
```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source venv/bin/activate
python3 -m logsentry.cli report --date "$(date -d 'yesterday' +%F)"
```

**`scripts/install_cron.sh`**:
```bash
#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CRON_LINE="0 1 * * * ${SCRIPT_DIR}/run_daily_report.sh >> ${SCRIPT_DIR}/../logs/cron.log 2>&1"

( crontab -l 2>/dev/null | grep -vF "run_daily_report.sh" ; echo "$CRON_LINE" ) | crontab -
echo "Cron job installed: runs daily report at 01:00."
```

All scripts must be made executable: `chmod +x scripts/*.sh`.

---

## 10. Error Handling Requirements

The agent must handle these explicitly, not as an afterthought:

1. **Malformed log line** — parser returns `None`, watcher logs a warning with the raw line (truncated to 200 chars) and a running malformed-line counter; never crashes the daemon.
2. **Log file doesn't exist yet at daemon startup** — retry on each poll cycle rather than crashing; log a warning once, not every cycle.
3. **Log file temporarily unreadable (permissions)** — on Ubuntu, `/var/log/*` often requires membership in the `adm` group; document this in the README as a setup step, don't silently swallow `PermissionError` forever without logging it.
4. **Database connection lost mid-run** — wrap inserts in a retry with exponential backoff (e.g., 1s, 2s, 4s, capped at 30s); if retries are exhausted, buffer entries in memory up to a sane cap (e.g., 10,000 entries) rather than losing them or growing unbounded.
5. **Rotation happening faster than the poll interval** (rare, but possible under extreme log volume) — document as a known limitation; the inotify stretch goal (7.3) reduces this risk window.
6. **Email send failure** — must not crash the alert evaluation loop; log the failure, still record the alert in `alert_history` with `email_sent = false`.

---

## 11. Testing Strategy

Use `pytest`. Required test coverage:

- **`test_parsers.py`** — for each parser, test a valid line (correct fields extracted), a malformed line (returns `None`, doesn't raise), and an edge case specific to that format (e.g., syslog line with no PID in brackets; nginx line with a non-numeric status; JSON line with missing `level` field).
- **`test_watcher.py`** — **critical test**: write lines to a temp file, run the watcher for one read cycle, rename the file (simulating rotation) and create a new file at the original path, write more lines, run another cycle, assert all lines from both files were captured exactly once (no drops, no duplicates). Also test the `copytruncate` case (truncate the same file without renaming).
- **`test_repository.py`** — run against a real test PostgreSQL database (a local Docker Postgres container or a dedicated `logsentry_test` database is fine) — assert batch insert + search filters work correctly. Do not mock the database for this layer; the SQL itself needs to be verified.
- **`test_alerts.py`** — mock `EmailNotifier.send` (via `pytest-mock`), assert `AlertManager` triggers correctly when the threshold is crossed and does not trigger when it isn't, and that `alert_history` is recorded either way.

---

## 12. Performance Considerations (be ready to explain these)

- **Batch inserts, not row-by-row.** `_read_new_lines` batches up to `batch_size` entries before calling `insert_entries`, which uses `execute_values` for a single multi-row `INSERT`. Row-by-row inserts under real log volume (hundreds of lines/sec on a busy server) would make the database round-trip the bottleneck.
- **Never load the whole log file into memory.** The watcher always reads line-by-line from a file handle positioned at the last known offset — never `.readlines()` the whole file.
- **Indexing matches actual query patterns** (Section 6) — built after deciding what the CLI and alerting actually query for, not guessed in advance.
- **Connection pooling** avoids the overhead of establishing a new TCP/auth handshake to PostgreSQL on every insert batch or CLI invocation.

---

## 13. Implementation Phases (build in this order)

1. **Phase 1 — Skeleton:** directory structure, `requirements.txt`, `config_loader.py`, `schema.sql` applied to a local PostgreSQL instance, `db/connection.py` pool setup.
2. **Phase 2 — Parsers:** `models.py`, `parsers/` (all three formats) + `test_parsers.py`, using the fixture log files in `tests/fixtures/`.
3. **Phase 3 — Watcher core:** `watcher.py` polling + rotation detection, tested against local files (not yet wired to the DB — print parsed entries to stdout first).
4. **Phase 4 — Repository:** `db/repository.py` batch insert + search + state persistence; wire the watcher to actually insert via the repository; `test_repository.py` against a real test DB.
5. **Phase 5 — CLI:** `cli.py` search/tail/report commands.
6. **Phase 6 — Alerting:** `alerts/manager.py`, `alerts/notifier.py`, `test_alerts.py` with mocked email.
7. **Phase 7 — Reporting:** `reports/generator.py`, `reports/charts.py`.
8. **Phase 8 — Bash automation:** all scripts in Section 9, made executable, tested manually (start/stop/status cycle).
9. **Phase 9 — Hardening:** implement all error-handling cases from Section 10; run the watcher against a real, busy `/var/log` source for at least an hour to surface real issues.
10. **Phase 10 — Docs:** README with setup instructions, architecture summary, and a `BENCHMARKS.md` populated with real measured numbers (see Section 15 — do not fabricate).

---

## 14. Manual Verification Checklist (run before considering this "done")

- [ ] Start the daemon, append lines to a watched log file, confirm they appear in `log_entries` within one poll interval.
- [ ] Rename the watched file and create a new one at the same path (simulating real `logrotate`), append to the new file, confirm the watcher picks it up without restart and without re-ingesting old data.
- [ ] Kill the daemon mid-run, restart it, confirm it resumes from the saved offset (no duplicate ingestion, no gap).
- [ ] Trigger an alert rule deliberately (e.g., generate 10+ ERROR lines quickly), confirm an email is sent (or, in test mode, confirm `EmailNotifier.send` was called with the right arguments) and `alert_history` has a row.
- [ ] Run `scripts/run_daily_report.sh` manually, confirm a row appears in `daily_reports` and a chart PNG is created in `reports/`.
- [ ] Run the full `pytest` suite — all tests pass.

---

## 15. Benchmarks to Measure (fill in AFTER building — never fabricate these)

Once working, measure and record actual numbers for:
- Lines ingested per second under a synthetic load test (write N lines/sec to a test log file, measure ingestion lag).
- End-to-end latency from a line being written to the log file to it appearing in PostgreSQL (p50/p99).
- Alert detection latency (time from threshold breach to email sent).

Record these in `BENCHMARKS.md` with the exact test methodology used, so the numbers are reproducible and defensible if asked about in an interview.

---

## 16. Resume Bullet Templates (fill in placeholders with REAL numbers only)

```
- Built a real-time log monitoring system in Python and PostgreSQL that parses
  [N] log formats (syslog, Nginx access logs, JSON application logs) and
  correctly handles log rotation via inode-based detection, preventing data
  loss across logrotate cycles.

- Designed a PostgreSQL schema with composite indexing on (source, severity,
  timestamp) to support sub-[X]ms filtered queries over [N]+ log entries,
  with batched inserts achieving [N] entries/sec sustained ingestion.

- Implemented a threshold-based alerting system with email notifications and
  a Bash-scripted automation layer (start/stop/cron) for unattended operation
  on Linux.
```

**Do not fill these in until the numbers are real and you can explain the measurement methodology if asked.**

---

## 17. Likely Interview Questions This Project Should Prepare You For

- "How does your system handle log rotation?" → explain inode comparison (7.3), both rotation modes (`create` vs `copytruncate`).
- "Why PostgreSQL instead of just grepping the files?" → structured querying, indexing, alerting over time windows, historical reporting — none of which scale with raw `grep`.
- "Why batch inserts?" → round-trip overhead per row at real log volumes (Section 12).
- "How would you scale this to monitor logs across multiple servers?" → honestly: out of scope for v1 (Section 1), but the natural next step is a lightweight agent per host shipping to a central ingestion endpoint (e.g., over HTTP or a message queue) rather than direct file access — be ready to reason about it even though it isn't built.
- "What happens if the database is down when a log line arrives?" → in-memory buffering with a cap, exponential backoff retry (Section 10).
- "Why didn't you use `watchdog`/inotify from the start?" → polling is simpler, has no extra dependency, and is easier to reason about correctness for; inotify is a deliberate, documented stretch goal once correctness is proven (7.3).

---

## 18. Anti-Patterns — Do Not Do These

- Do not use string formatting/f-strings to build SQL queries — always parameterized queries.
- Do not `.readlines()` an entire log file into memory.
- Do not insert log entries one row at a time in the watcher's hot path.
- Do not hardcode credentials anywhere in committed files — `.env` only, gitignored.
- Do not skip the rotation-handling logic in Section 7.3 to "save time" — this is the single most important piece of this project's credibility.
- Do not fabricate or estimate the numbers in Section 15/16 — measure them.