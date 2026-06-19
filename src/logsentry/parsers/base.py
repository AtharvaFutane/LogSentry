from abc import ABC, abstractmethod
from typing import Optional
from logsentry.models import LogEntry

class LogParser(ABC):
    @abstractmethod
    def parse_line(self, raw_line: str, source_name: str) -> Optional[LogEntry]:
        """Return a LogEntry, or None if the line is malformed/unparseable.
        Must never raise on malformed input — log a warning and return None."""
        pass
