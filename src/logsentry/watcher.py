import os
import time
import logging

class LogWatcher:
    def __init__(self, source, parser, repository, poll_interval=2.0, batch_size=100):
        self.source = source            # source is expected to be an object with id, file_path, name
        self.parser = parser
        self.repository = repository
        self.poll_interval = poll_interval
        self.batch_size = batch_size
        self._fh = None
        self._inode = None
        self._offset = 0

    def start(self):
        state = self.repository.get_state(self.source.id)
        self._inode = state.inode if state else None
        self._offset = state.byte_offset if state else 0
        self._open_file()
        
        while True:
            self._check_rotation()
            self._read_new_lines()
            time.sleep(self.poll_interval)
            
    def process_once(self):
        """For testing: runs one cycle of check_rotation and read_new_lines."""
        if not self._fh:
            self._open_file()
        self._check_rotation()
        self._read_new_lines()

    def _open_file(self):
        try:
            self._fh = open(self.source.file_path, "r")
        except FileNotFoundError:
            logging.warning(f"File not found: {self.source.file_path}. Will retry later.")
            self._fh = None
            return
            
        current_inode = os.fstat(self._fh.fileno()).st_ino
        if self._inode is not None and current_inode == self._inode:
            # Resuming on the same file we left off on — seek to saved offset
            self._fh.seek(self._offset)
        else:
            # First run, or the inode changed since we last saved state
            if self._offset == 0 and self._inode is None:
                pass  # brand new source: read from start
            else:
                self._fh.seek(0, os.SEEK_END)
            self._offset = self._fh.tell()
            
        self._inode = current_inode

    def _check_rotation(self):
        if not self._fh:
            self._open_file()
            return
            
        try:
            disk_inode = os.stat(self.source.file_path).st_ino
        except FileNotFoundError:
            return  # file momentarily missing during rotation; retry next poll
            
        if disk_inode != self._inode:
            logging.info(f"Rotation detected for {self.source.file_path} (inode changed)")
            self._fh.close()
            self._inode = None
            self._offset = 0
            self._open_file()
            return
            
        # copytruncate case: same inode, but file shrank under us
        current_size = os.fstat(self._fh.fileno()).st_size
        if current_size < self._offset:
            logging.info(f"Truncation detected for {self.source.file_path} (size shrank)")
            self._fh.seek(0)
            self._offset = 0

    def _read_new_lines(self):
        if not self._fh:
            return
            
        batch = []
        for line in self._fh:
            entry = self.parser.parse_line(line.rstrip("\n"), self.source.name)
            if entry:
                batch.append(entry)
            else:
                logging.warning(f"Failed to parse line: {line.rstrip()[:200]}")
                
            if len(batch) >= self.batch_size:
                self._flush(batch)
                batch = []
                
        if batch:
            self._flush(batch)
            
        current_offset = self._fh.tell()
        if current_offset != self._offset:
            self._offset = current_offset
            self.repository.save_state(self.source.id, self._inode, self._offset)

    def _flush(self, batch):
        self.repository.insert_entries(batch)
