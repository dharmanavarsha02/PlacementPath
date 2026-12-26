from collections import defaultdict, deque
from threading import Lock
import time


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by (bucket, user_id)."""

    def __init__(self) -> None:
        self._events: dict[tuple[str, int | str], deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check_and_record(
        self,
        bucket: str,
        user_id: int | str,
        max_requests: int,
        window_seconds: int,
    ) -> tuple[bool, int]:
        """Returns (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds
        key = (bucket, user_id)

        with self._lock:
            queue = self._events[key]
            while queue and queue[0] <= cutoff:
                queue.popleft()

            if len(queue) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - queue[0])) + 1)
                return False, retry_after

            queue.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


rate_limiter = SlidingWindowRateLimiter()
