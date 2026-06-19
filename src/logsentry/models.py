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
