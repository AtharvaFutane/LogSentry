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
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE INDEX idx_log_entries_message_trgm
    ON log_entries USING gin (message gin_trgm_ops);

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
