"""Small in-process sliding-window rate limiter.

This protects authentication endpoints from brute-force attempts. It is
per-process; deployments running multiple workers should also apply a
platform-level rate limit, or move counters to shared storage.
"""

import time
from collections import deque
from collections.abc import Callable
from threading import Lock

from fastapi import Depends, HTTPException, Request

from app.config import settings


class SlidingWindowLimiter:
    """Track request timestamps per key."""

    def __init__(self):

        self._events: dict[str, deque[float]] = {}
        self._lock = Lock()

    def check(
        self,
        key: str,
        limit: int,
        window_seconds: int,
    ) -> tuple[bool, int]:
        """Return ``(allowed, retry_after_seconds)``."""

        if limit <= 0 or window_seconds <= 0:
            return True, 0

        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:

            events = self._events.setdefault(key, deque())

            while events and events[0] <= cutoff:
                events.popleft()

            if len(events) >= limit:

                retry_after = max(
                    1,
                    int(window_seconds - (now - events[0])) + 1,
                )

                return False, retry_after

            events.append(now)

            if len(self._events) > 10000:
                self._prune(cutoff)

            return True, 0

    def _prune(self, cutoff: float) -> None:

        stale = [
            key
            for key, events in self._events.items()
            if not events or events[-1] <= cutoff
        ]

        for key in stale:
            self._events.pop(key, None)


limiter = SlidingWindowLimiter()


def rate_limit(
    scope: str,
    limit: int,
    window_seconds: int | None = None,
) -> Callable[..., None]:
    """Create a dependency that limits a route per client IP."""

    window = window_seconds or settings.rate_limit_window_seconds

    def dependency(request: Request) -> None:

        if not settings.rate_limit_enabled:
            return

        client = request.client.host if request.client else "unknown"

        allowed, retry_after = limiter.check(
            key=f"{scope}:{client}",
            limit=limit,
            window_seconds=window,
        )

        if not allowed:

            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please try again shortly.",
                headers={"Retry-After": str(retry_after)},
            )

    return dependency


LoginRateLimit = Depends(
    rate_limit("auth-login", settings.login_rate_limit)
)

RegisterRateLimit = Depends(
    rate_limit("auth-register", settings.register_rate_limit)
)
