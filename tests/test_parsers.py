import pytest
from datetime import datetime, timezone
from logsentry.parsers.syslog_parser import SyslogParser
from logsentry.parsers.nginx_parser import NginxAccessLogParser
from logsentry.parsers.json_parser import JSONLogParser
from logsentry.parsers.factory import ParserFactory

def test_syslog_parser():
    parser = SyslogParser()
    
    # Valid line
    line = "Jun 19 14:32:01 hostname sshd[1234]: Failed password for invalid user admin from 192.168.1.5 port 51234 ssh2"
    entry = parser.parse_line(line, "syslog")
    
    assert entry is not None
    assert entry.source_name == "syslog"
    assert entry.severity == "ERROR"  # Because of "fail"
    assert entry.message == "Failed password for invalid user admin from 192.168.1.5 port 51234 ssh2"
    assert entry.metadata["host"] == "hostname"
    assert entry.metadata["process"] == "sshd"
    assert entry.metadata["pid"] == "1234"
    assert entry.timestamp.month == 6
    assert entry.timestamp.day == 19
    
    # Edge case: no PID
    line2 = "Jun 19 14:40:00 hostname some_process: Just a message"
    entry2 = parser.parse_line(line2, "syslog")
    assert entry2 is not None
    assert entry2.metadata["process"] == "some_process"
    assert "pid" not in entry2.metadata
    assert entry2.severity == "INFO"
    
    # Malformed line
    line3 = "invalid line format"
    entry3 = parser.parse_line(line3, "syslog")
    assert entry3 is None

def test_nginx_parser():
    parser = NginxAccessLogParser()
    
    # Valid line
    line = '192.168.1.1 - - [19/Jun/2026:14:32:01 +0000] "GET /api/users HTTP/1.1" 200 1024 "-" "Mozilla/5.0"'
    entry = parser.parse_line(line, "nginx")
    
    assert entry is not None
    assert entry.source_name == "nginx"
    assert entry.severity == "INFO"
    assert entry.message == "GET /api/users 200"
    assert entry.metadata["ip"] == "192.168.1.1"
    assert entry.metadata["status"] == 200
    assert entry.metadata["size"] == 1024
    
    # Valid line with 500 error
    line2 = '192.168.1.2 - - [19/Jun/2026:14:36:20 +0000] "GET /api/data HTTP/1.1" 500 256 "-" "Agent"'
    entry2 = parser.parse_line(line2, "nginx")
    assert entry2 is not None
    assert entry2.severity == "ERROR"
    
    # Edge case: non-numeric status (should not match regex)
    line3 = '192.168.1.2 - - [19/Jun/2026:14:36:20 +0000] "GET /api/data HTTP/1.1" ABC 256 "-" "Agent"'
    entry3 = parser.parse_line(line3, "nginx")
    assert entry3 is None

def test_json_parser():
    parser = JSONLogParser()
    
    # Valid line
    line = '{"timestamp": "2026-06-19T14:32:01Z", "level": "ERROR", "message": "DB connection failed", "service": "api"}'
    entry = parser.parse_line(line, "json")
    
    assert entry is not None
    assert entry.source_name == "json"
    assert entry.severity == "ERROR"
    assert entry.message == "DB connection failed"
    assert entry.metadata["service"] == "api"
    
    # Edge case: missing level
    line2 = '{"timestamp": "2026-06-19T14:36:20Z", "message": "Missing level field", "service": "api"}'
    entry2 = parser.parse_line(line2, "json")
    assert entry2 is not None
    assert entry2.severity == "INFO"  # Default
    
    # Malformed line
    line3 = "not json"
    entry3 = parser.parse_line(line3, "json")
    assert entry3 is None

def test_parser_factory():
    assert isinstance(ParserFactory.get_parser("syslog"), SyslogParser)
    assert isinstance(ParserFactory.get_parser("nginx_access"), NginxAccessLogParser)
    assert isinstance(ParserFactory.get_parser("json"), JSONLogParser)
    
    with pytest.raises(ValueError):
        ParserFactory.get_parser("unknown")
