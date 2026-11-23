"""Small in-memory rate limiter / lockout for auth endpoints (per process)."""
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request


class AttemptLimiter:
    """Allow at most `max_attempts` recorded attempts per key within `window` seconds."""

    def __init__(self, max_attempts: int, window: float):
        self.max_attempts = max_attempts
        self.window = window
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque:
        q = self._hits[key]
        while q and now - q[0] > self.window:
            q.popleft()
        if not q:
            self._hits.pop(key, None)
        return q

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            q = self._prune(key, now)
            if len(q) >= self.max_attempts:
                retry = int(self.window - (now - q[0])) + 1
                raise HTTPException(
                    status_code=429,
                    detail="Too many attempts. Try again later.",
                    headers={"Retry-After": str(retry)},
                )

    def record(self, key: str) -> None:
        with self._lock:
            self._hits[key].append(time.monotonic())

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


# 5 failed logins per email+IP, and 10 registrations per IP, per 15 minutes
login_failures = AttemptLimiter(max_attempts=5, window=15 * 60)
register_attempts = AttemptLimiter(max_attempts=10, window=15 * 60)
