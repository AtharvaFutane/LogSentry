import re
import logging
from datetime import datetime, timezone
from typing import Optional
from logsentry.models import LogEntry
from logsentry.parsers.base import LogParser

NGINX_RE = re.compile(
    r'^(?P<ip>\S+) \S+ \S+ \[(?P<timestamp>[^\]]+)\] '
    r'"(?P<method>\S+) (?P<path>\S+) (?P<protocol>[^"]+)" '
    r'(?P<status>\d+) (?P<size>\d+)'
)

class NginxAccessLogParser(LogParser):
    def parse_line(self, raw_line: str, source_name: str) -> Optional[LogEntry]:
        match = NGINX_RE.search(raw_line)
        if not match:
            logging.warning(f"NginxAccessLogParser: Malformed line (truncated): {raw_line[:200]}")
            return None
            
        groupdict = match.groupdict()
        
        # Timestamp format: 19/Jun/2026:14:32:01 +0000
        ts_str = groupdict["timestamp"]
        try:
            timestamp = datetime.strptime(ts_str, "%d/%b/%Y:%H:%M:%S %z")
        except ValueError as e:
            logging.warning(f"NginxAccessLogParser: Invalid date format: {e} in line: {raw_line[:200]}")
            return None

        status = int(groupdict["status"])
        
        if status >= 500:
            severity = "ERROR"
        elif status >= 400:
            severity = "WARNING"
        else:
            severity = "INFO"
            
        message = f'{groupdict["method"]} {groupdict["path"]} {status}'
        
        metadata = {
            "ip": groupdict["ip"],
            "method": groupdict["method"],
            "path": groupdict["path"],
            "status": status,
            "size": int(groupdict["size"]),
            "protocol": groupdict["protocol"]
        }
            
        return LogEntry(
            timestamp=timestamp,
            severity=severity,
            message=message,
            raw_line=raw_line,
            source_name=source_name,
            metadata=metadata
        )
