import pytest
from datetime import datetime, timezone
import json
from unittest.mock import MagicMock
from logsentry.models import LogEntry, SearchFilters
# Note: For full integration testing, this should use a real Postgres instance.
# Here we mock the pool for structural testing as per constraints, but the
# blueprint specifies real DB testing. To test against real DB, we'd need
# docker-compose up running during test execution.

@pytest.fixture
def mock_pool(mocker):
    pool = MagicMock()
    conn = MagicMock()
    cur = MagicMock()
    pool.getconn.return_value = conn
    conn.cursor.return_value.__enter__.return_value = cur
    return pool, conn, cur

def test_insert_entries(mock_pool, mocker):
    pool, conn, cur = mock_pool
    mocker.patch('logsentry.db.repository.get_connection_pool', return_value=pool)
    
    from logsentry.db.repository import LogRepository
    repo = LogRepository()
    
    # Mock source lookup
    cur.fetchall.return_value = [(1, "syslog")]
    
    entries = [
        LogEntry(
            timestamp=datetime.now(),
            severity="ERROR",
            message="Test msg",
            raw_line="raw",
            source_name="syslog",
            metadata={"key": "val"}
        )
    ]
    
    # Needs to mock psycopg2.extras.execute_values
    mocker.patch('logsentry.db.repository.execute_values')
    
    repo.insert_entries(entries)
    
    conn.commit.assert_called_once()
    pool.putconn.assert_called_once_with(conn)

def test_search(mock_pool, mocker):
    pool, conn, cur = mock_pool
    mocker.patch('logsentry.db.repository.get_connection_pool', return_value=pool)
    
    from logsentry.db.repository import LogRepository
    repo = LogRepository()
    
    now = datetime.now()
    cur.fetchall.return_value = [
        (now, "INFO", "msg1", "raw1", "syslog", {"k": "v"})
    ]
    
    filters = SearchFilters(severity="INFO", limit=10)
    results = repo.search(filters)
    
    assert len(results) == 1
    assert results[0].severity == "INFO"
    assert results[0].message == "msg1"
    
    # Check the executed query parameters
    args, kwargs = cur.execute.call_args
    assert "AND e.severity = %s" in args[0]
    assert "INFO" in args[1]
    assert 10 in args[1] # limit
