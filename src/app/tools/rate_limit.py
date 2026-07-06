"""
Async per-tool rate limiting (sliding window).

Uses a monotonic clock so wall-clock changes do not skew limits. Disabled when
MCP_RATE_LIMIT_MAX_CALLS is 0.
"""

import asyncio
import time
from collections import defaultdict, deque


class _NoopLimiter:
    """No rate limiting when MCP_RATE_LIMIT_MAX_CALLS is 0."""

    async def acquire(self, key: str) -> None:
        return


class AsyncSlidingWindowLimiter:
    """
    Allow at most ``max_calls`` events per ``window_seconds`` per key.

    Keys are typically MCP tool names. Not thread-safe for threads; safe under
    concurrent asyncio tasks sharing one event loop.
    """

    def __init__(self, max_calls: int, window_seconds: float) -> None:
        self._max = max_calls
        self._window = window_seconds
        self._lock = asyncio.Lock()
        self._events: dict[str, deque[float]] = defaultdict(deque)

    async def acquire(self, key: str) -> None:
        async with self._lock:
            now = time.monotonic()
            q = self._events[key]
            while q and now - q[0] >= self._window:
                q.popleft()
            if len(q) >= self._max:
                oldest = q[0]
                retry_after = self._window - (now - oldest)
                raise ValueError(
                    f"MCP rate limit exceeded for tool {key!r}: maximum {self._max} calls per "
                    f"{self._window:.0f}s. Retry after {max(retry_after, 0.05):.1f}s."
                )
            q.append(now)


_limiter: AsyncSlidingWindowLimiter | _NoopLimiter | None = None
_limiter_init_lock = asyncio.Lock()


async def acquire_tool_slot(tool_name: str) -> None:
    """
    Block or raise if this tool has exceeded its sliding-window quota.

    Args:
        tool_name: MCP tool name (e.g. ``run_select_query``).

    Raises:
        ValueError: When the limit is exceeded (includes retry hint).
    """
    global _limiter
    if _limiter is None:
        async with _limiter_init_lock:
            if _limiter is None:
                from app.config.settings import get_settings

                s = get_settings()
                if s.rate_limit_max_calls <= 0:
                    _limiter = _NoopLimiter()
                else:
                    _limiter = AsyncSlidingWindowLimiter(
                        s.rate_limit_max_calls,
                        float(s.rate_limit_window_seconds),
                    )
    await _limiter.acquire(tool_name)


def reset_limiter_for_tests() -> None:
    """Clear singleton limiter (tests only)."""
    global _limiter
    _limiter = None
