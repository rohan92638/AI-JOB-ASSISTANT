"""
A tiny cache stored in one SQLite file, so repeated searches don't use up API calls.

Only job search results are cached. No user data or resumes are stored.
"""
import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path


class Cache:
    def __init__(self, db_path: str, ttl_hours: int):
        self.db_path = db_path
        self.ttl_seconds = ttl_hours * 3600
        self._lock = threading.Lock()
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT NOT NULL, expires_at REAL NOT NULL)"
            )

    @contextmanager
    def _connect(self):
        """Open a connection, commit on success, and always close it."""
        conn = sqlite3.connect(self.db_path, timeout=5)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def get(self, key: str):
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT value, expires_at FROM cache WHERE key = ?", (key,)).fetchone()
            if not row:
                return None
            value, expires_at = row
            if expires_at < time.time():
                conn.execute("DELETE FROM cache WHERE key = ?", (key,))
                return None
            return json.loads(value)

    def set(self, key: str, value) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO cache (key, value, expires_at) VALUES (?, ?, ?)",
                (key, json.dumps(value), time.time() + self.ttl_seconds),
            )
            # Clean up old rows now and then
            conn.execute("DELETE FROM cache WHERE expires_at < ?", (time.time(),))
