from logsentry.parsers.base import LogParser
from logsentry.parsers.syslog_parser import SyslogParser
from logsentry.parsers.nginx_parser import NginxAccessLogParser
from logsentry.parsers.json_parser import JSONLogParser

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
