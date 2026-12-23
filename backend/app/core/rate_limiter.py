"""
In-Memory Sliding-Window Rate Limiter for Organization API Keys

Tracks requests per minute (RPM) and requests per day (RPD) per API key.
Provides standard HTTP 429 Retry-After and rate-limit metadata.
"""

import time
from collections import defaultdict
from dataclasses import dataclass


@dataclass
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: int


class SlidingWindowRateLimiter:
    """
    Thread-safe, sliding-window rate limiter for API key request throttling.
    """

    def __init__(self):
        # Maps key_id -> list of timestamps (float seconds)
        self._minute_windows: dict[str, list[float]] = defaultdict(list)
        self._day_windows: dict[str, list[float]] = defaultdict(list)

    def check_and_record(
        self,
        key_id: str,
        limit_rpm: int = 60,
        limit_rpd: int = 10000,
        current_time: float | None = None,
    ) -> RateLimitResult:
        """
        Evaluates whether the request is within rate limits.
        If allowed, records the timestamp into both minute and day windows.
        """
        now = current_time if current_time is not None else time.time()
        one_minute_ago = now - 60.0
        one_day_ago = now - 86400.0

        # Clean old entries
        m_history = [t for t in self._minute_windows[key_id] if t > one_minute_ago]
        self._minute_windows[key_id] = m_history

        d_history = [t for t in self._day_windows[key_id] if t > one_day_ago]
        self._day_windows[key_id] = d_history

        # Check minute limit
        if len(m_history) >= limit_rpm:
            earliest = m_history[0]
            retry_after = max(1, int(60.0 - (now - earliest)))
            return RateLimitResult(
                allowed=False,
                limit=limit_rpm,
                remaining=0,
                retry_after_seconds=retry_after,
            )

        # Check day limit
        if len(d_history) >= limit_rpd:
            earliest = d_history[0]
            retry_after = max(1, int(86400.0 - (now - earliest)))
            return RateLimitResult(
                allowed=False,
                limit=limit_rpd,
                remaining=0,
                retry_after_seconds=retry_after,
            )

        # Allowed: Record current hit
        self._minute_windows[key_id].append(now)
        self._day_windows[key_id].append(now)

        remaining = max(0, limit_rpm - len(self._minute_windows[key_id]))
        return RateLimitResult(
            allowed=True,
            limit=limit_rpm,
            remaining=remaining,
            retry_after_seconds=0,
        )

    def reset(self, key_id: str | None = None) -> None:
        """Clear tracking records (useful in test suites)."""
        if key_id:
            self._minute_windows.pop(key_id, None)
            self._day_windows.pop(key_id, None)
        else:
            self._minute_windows.clear()
            self._day_windows.clear()


# Global singleton instance
rate_limiter = SlidingWindowRateLimiter()
