"""In-memory sliding-window rate limiter (pure Python, no framework imports).
Per-process only: if you run several server instances, move this to Redis (documented in docs/OPERATIONS.md)."""
import time
from collections import deque
from collections.abc import Callable


class SlidingWindowLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}

    def check(self, key: str, limit: int, window: float) -> tuple[bool, int]:
        """Record a hit. Returns (allowed, retry_after_seconds)."""
        now = self._clock()
        q = self._hits.setdefault(key, deque())
        while q and now - q[0] >= window:
            q.popleft()
        if len(q) >= limit:
            return False, max(1, int(window - (now - q[0])) + 1)
        q.append(now)
        if len(self._hits) > 5000:  # keep memory bounded
            for k in [k for k, v in self._hits.items() if not v or now - v[-1] >= window][:1000]:
                self._hits.pop(k, None)
        return True, 0

    def reset(self) -> None:
        self._hits.clear()


limiter = SlidingWindowLimiter()
