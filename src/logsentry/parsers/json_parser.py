import json
import logging
from datetime import datetime
from typing import Optional
from logsentry.models import LogEntry
from logsentry.parsers.base import LogParser

class JSONLogParser(LogParser):
    def parse_line(self, raw_line: str, source_name: str) -> Optional[LogEntry]:
        try:
            data = json.loads(raw_line)
        except json.JSONDecodeError:
            logging.warning(f"JSONLogParser: Malformed JSON (truncated): {raw_line[:200]}")
            return None
            
        # Extract required fields
        ts_str = data.get("timestamp")
        level_str = data.get("level", "INFO")
        message = data.get("message", "")
        
        if not ts_str:
            logging.warning(f"JSONLogParser: Missing timestamp in line: {raw_line[:200]}")
            return None
            
        try:
            # Assume ISO format, e.g., "2026-06-19T14:32:01Z"
            if ts_str.endswith("Z"):
                ts_str = ts_str[:-1] + "+00:00"
            timestamp = datetime.fromisoformat(ts_str)
        except ValueError as e:
            logging.warning(f"JSONLogParser: Invalid date format: {e} in line: {raw_line[:200]}")
            return None
            
        # Map level to severity
        severity = str(level_str).upper()
        if severity not in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
            severity = "INFO"
            
        metadata = {k: v for k, v in data.items() if k not in ["timestamp", "level", "message"]}
            
        return LogEntry(
            timestamp=timestamp,
            severity=severity,
            message=str(message),
            raw_line=raw_line,
            source_name=source_name,
            metadata=metadata
        )
