import re
import logging
from datetime import datetime
from typing import Optional
from logsentry.models import LogEntry
from logsentry.parsers.base import LogParser

SYSLOG_RE = re.compile(
    r'^(?P<month>\w{3})\s+(?P<day>\d{1,2})\s+(?P<time>\d{2}:\d{2}:\d{2})\s+'
    r'(?P<host>\S+)\s+(?P<process>\S+?)(\[(?P<pid>\d+)\])?:\s+(?P<message>.*)$'
)

class SyslogParser(LogParser):
    def parse_line(self, raw_line: str, source_name: str) -> Optional[LogEntry]:
        match = SYSLOG_RE.match(raw_line)
        if not match:
            logging.warning(f"SyslogParser: Malformed line (truncated): {raw_line[:200]}")
            return None
            
        groupdict = match.groupdict()
        
        # Parse timestamp
        # Year is not present in standard syslog. Assume current year, handle rollover.
        now = datetime.now()
        month_str = groupdict["month"]
        day_str = groupdict["day"]
        time_str = groupdict["time"]
        
        try:
            # Parse month/day/time first
            dt_no_year = datetime.strptime(f"{month_str} {day_str} {time_str}", "%b %d %H:%M:%S")
            year = now.year
            
            # December to January rollover
            if dt_no_year.month == 12 and now.month == 1:
                year -= 1
                
            timestamp = dt_no_year.replace(year=year)
        except ValueError as e:
            logging.warning(f"SyslogParser: Invalid date format: {e} in line: {raw_line[:200]}")
            return None

        message = groupdict["message"]
        
        # Severity is not explicit. Derive from keywords.
        msg_lower = message.lower()
        if any(kw in msg_lower for kw in ["fail", "error", "denied", "fatal", "crit"]):
            severity = "ERROR"
        elif any(kw in msg_lower for kw in ["warn"]):
            severity = "WARNING"
        else:
            severity = "INFO"
            
        metadata = {
            "host": groupdict["host"],
            "process": groupdict["process"]
        }
        if groupdict["pid"]:
            metadata["pid"] = groupdict["pid"]
            
        return LogEntry(
            timestamp=timestamp,
            severity=severity,
            message=message,
            raw_line=raw_line,
            source_name=source_name,
            metadata=metadata
        )
