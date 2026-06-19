import os
import pytest
import tempfile
from collections import namedtuple
from logsentry.watcher import LogWatcher
from logsentry.models import LogEntry, WatchState

# Mocks
Source = namedtuple('Source', ['id', 'file_path', 'name'])

class MockParser:
    def parse_line(self, raw_line: str, source_name: str):
        if raw_line == "invalid":
            return None
        return LogEntry(None, "INFO", raw_line, raw_line, source_name, {})

class MockRepository:
    def __init__(self):
        self.entries = []
        self.state = None
        
    def insert_entries(self, entries):
        self.entries.extend(entries)
        
    def get_state(self, source_id):
        return self.state
        
    def save_state(self, source_id, inode, offset):
        self.state = WatchState(source_id, inode, offset)

def test_watcher_rotation_detection():
    with tempfile.TemporaryDirectory() as temp_dir:
        log_path = os.path.join(temp_dir, "test.log")
        
        source = Source(1, log_path, "test_source")
        parser = MockParser()
        repository = MockRepository()
        
        watcher = LogWatcher(source, parser, repository)
        
        # 1. Create file and write some lines
        with open(log_path, "w") as f:
            f.write("line1\nline2\n")
            
        watcher.process_once()
        assert len(repository.entries) == 2
        assert repository.entries[0].message == "line1"
        assert repository.entries[1].message == "line2"
        
        # 2. Simulate rotation: rename and create new file
        rotated_path = os.path.join(temp_dir, "test.log.1")
        if watcher._fh:
            watcher._fh.close()
        os.rename(log_path, rotated_path)
        with open(log_path, "w") as f:
            f.write("line3\nline4\n")
            
        watcher.process_once()
        assert len(repository.entries) == 4
        assert repository.entries[2].message == "line3"
        assert repository.entries[3].message == "line4"
        
        if watcher._fh:
            watcher._fh.close()

def test_watcher_copytruncate_detection():
    with tempfile.TemporaryDirectory() as temp_dir:
        log_path = os.path.join(temp_dir, "test.log")
        
        source = Source(1, log_path, "test_source")
        parser = MockParser()
        repository = MockRepository()
        
        watcher = LogWatcher(source, parser, repository)
        
        # 1. Write initial lines
        with open(log_path, "w") as f:
            f.write("line1\nline2\n")
            
        watcher.process_once()
        assert len(repository.entries) == 2
        
        # 2. Simulate copytruncate (truncate without renaming)
        with open(log_path, "w") as f:
            f.write("line3\n")
            
        watcher.process_once()
        assert len(repository.entries) == 3
        assert repository.entries[2].message == "line3"

        if watcher._fh:
            watcher._fh.close()
