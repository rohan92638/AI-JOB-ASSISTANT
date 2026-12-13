"""
Simple rate limiter: each IP address may make N requests per minute.

Because the app has no login, this stops strangers from using up
your free job-API quota.
"""
import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, max_calls: int, period_seconds: float = 60.0):
        self.max_calls = max_calls
        self.period = period_seconds
        self._calls: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        """Record one request for `key`. Returns False if the limit is reached."""
        if self.max_calls <= 0:  # 0 = no limit
            return True
        now = time.monotonic() if now is None else now
        with self._lock:
            calls = self._calls[key]
            while calls and now - calls[0] >= self.period:
                calls.popleft()
            if len(calls) >= self.max_calls:
                return False
            calls.append(now)
            return True

    def retry_after(self, key: str, now: float | None = None) -> int:
        now = time.monotonic() if now is None else now
        calls = self._calls.get(key)
        if not calls:
            return 0
        return max(1, int(self.period - (now - calls[0])) + 1)


def client_ip(headers: dict, fallback: str | None) -> str:
    """Real client IP, also behind a proxy like Render (X-Forwarded-For)."""
    forwarded = headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return fallback or "unknown"
