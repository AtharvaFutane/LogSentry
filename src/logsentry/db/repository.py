import json
import logging
from typing import Optional, Tuple, List
from psycopg2.extras import execute_values
from psycopg2 import sql
from logsentry.models import LogEntry, WatchState, SearchFilters
from logsentry.db.connection import get_connection_pool

class LogRepository:
    def __init__(self):
        self.pool = get_connection_pool()

    def insert_entries(self, entries: list[LogEntry]):
        """Batch insert log entries."""
        if not entries:
            return
            
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                # Need to look up source_id for each source_name. We can do this efficiently
                # by fetching all sources once. For a real app, this should be cached.
                cur.execute("SELECT id, name FROM log_sources")
                sources = {row[1]: row[0] for row in cur.fetchall()}
                
                rows = []
                for e in entries:
                    source_id = sources.get(e.source_name)
                    if source_id is None:
                        logging.error(f"Unknown source name: {e.source_name}")
                        continue
                        
                    rows.append((
                        source_id, e.timestamp, e.severity, e.message,
                        e.raw_line, json.dumps(e.metadata)
                    ))
                
                if not rows:
                    return
                    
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
        """Search log entries using parameterized queries."""
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                query_parts = ["SELECT e.timestamp, e.severity, e.message, e.raw_line, s.name, e.metadata FROM log_entries e JOIN log_sources s ON e.source_id = s.id WHERE 1=1"]
                params = []
                
                if filters.source_name:
                    query_parts.append("AND s.name = %s")
                    params.append(filters.source_name)
                    
                if filters.severity:
                    query_parts.append("AND e.severity = %s")
                    params.append(filters.severity)
                    
                if filters.start_time:
                    query_parts.append("AND e.timestamp >= %s")
                    params.append(filters.start_time)
                    
                if filters.end_time:
                    query_parts.append("AND e.timestamp <= %s")
                    params.append(filters.end_time)
                    
                if filters.keyword:
                    query_parts.append("AND e.message ILIKE %s")
                    params.append(f"%{filters.keyword}%")
                    
                query_parts.append("ORDER BY e.timestamp DESC LIMIT %s")
                params.append(filters.limit)
                
                query = " ".join(query_parts)
                cur.execute(query, params)
                
                results = []
                for row in cur.fetchall():
                    results.append(LogEntry(
                        timestamp=row[0],
                        severity=row[1],
                        message=row[2],
                        raw_line=row[3],
                        source_name=row[4],
                        metadata=row[5]
                    ))
                return results
        finally:
            self.pool.putconn(conn)

    def get_state(self, source_id: int) -> Optional[WatchState]:
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT inode, byte_offset FROM watch_state WHERE source_id = %s",
                    (source_id,)
                )
                row = cur.fetchone()
                if row:
                    return WatchState(source_id=source_id, inode=row[0], byte_offset=row[1])
                return None
        finally:
            self.pool.putconn(conn)

    def save_state(self, source_id: int, inode: int, offset: int):
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO watch_state (source_id, inode, byte_offset, updated_at)
                       VALUES (%s, %s, %s, now())
                       ON CONFLICT (source_id) DO UPDATE 
                       SET inode = EXCLUDED.inode, 
                           byte_offset = EXCLUDED.byte_offset,
                           updated_at = now()""",
                    (source_id, inode, offset)
                )
            conn.commit()
        finally:
            self.pool.putconn(conn)

    def count_recent(self, severity: str, window_minutes: int) -> Tuple[int, List[str]]:
        """Used by alerting. Returns count and sample messages."""
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT message FROM log_entries 
                       WHERE severity = %s AND timestamp >= now() - interval '%s minutes'
                       ORDER BY timestamp DESC""",
                    (severity, window_minutes)
                )
                rows = cur.fetchall()
                count = len(rows)
                samples = [row[0] for row in rows[:5]] # Up to 5 samples
                return count, samples
        finally:
            self.pool.putconn(conn)
            
    def record_alert(self, rule_id: int, matched_count: int, sample_messages: List[str], email_sent: bool):
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO alert_history 
                       (rule_id, matched_count, sample_messages, email_sent)
                       VALUES (%s, %s, %s, %s)""",
                    (rule_id, matched_count, sample_messages, email_sent)
                )
            conn.commit()
        finally:
            self.pool.putconn(conn)

    def get_daily_stats(self, report_date) -> Tuple[int, dict, list]:
        """Used by reporting."""
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                # 1. Total entries and severity breakdown
                cur.execute(
                    """SELECT severity, COUNT(*) FROM log_entries 
                       WHERE timestamp >= %s AND timestamp < %s + interval '1 day'
                       GROUP BY severity""",
                    (report_date, report_date)
                )
                breakdown = {}
                total = 0
                for row in cur.fetchall():
                    breakdown[row[0]] = row[1]
                    total += row[1]
                    
                # 2. Top errors
                cur.execute(
                    """SELECT message, COUNT(*) as c FROM log_entries 
                       WHERE severity = 'ERROR' AND timestamp >= %s AND timestamp < %s + interval '1 day'
                       GROUP BY message ORDER BY c DESC LIMIT 10""",
                    (report_date, report_date)
                )
                top_errors = [{"message": row[0], "count": row[1]} for row in cur.fetchall()]
                
                return total, breakdown, top_errors
        finally:
            self.pool.putconn(conn)
            
    def save_daily_report(self, report_date, total, breakdown, top_errors, chart_path):
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO daily_reports 
                       (report_date, total_entries, severity_breakdown, top_errors, chart_path)
                       VALUES (%s, %s, %s, %s, %s)
                       ON CONFLICT (report_date) DO UPDATE 
                       SET total_entries = EXCLUDED.total_entries,
                           severity_breakdown = EXCLUDED.severity_breakdown,
                           top_errors = EXCLUDED.top_errors,
                           chart_path = EXCLUDED.chart_path,
                           generated_at = now()""",
                    (report_date, total, json.dumps(breakdown), json.dumps(top_errors), chart_path)
                )
            conn.commit()
        finally:
            self.pool.putconn(conn)
