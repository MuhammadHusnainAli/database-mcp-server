"""
Async TTL cache for schema-introspection tool results.

Schema reads (table lists, column metadata, indexes, foreign keys) change only
when DDL runs, so serving them from a short-lived cache avoids repeated
information_schema round-trips. Any mutating tool invalidates the cache so a
read never returns a stale picture after a write.

Cache keys are namespaced strings (e.g. ``"schema:full"`` or
``"table:users:columns"``) so per-table entries can be invalidated in isolation.
TTL of 0 disables caching entirely (every call loads fresh).
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

_log = logging.getLogger("database-mcp-server.schema_cache")


class SchemaCache:
    """
    In-memory time-to-live cache guarded by an asyncio lock.

    Attributes:
        ttl: Seconds an entry stays fresh. 0 disables caching.
    """

    def __init__(self, ttl: float) -> None:
        self.ttl = ttl
        self._store: dict[str, tuple[float, Any]] = {}
        self._lock = asyncio.Lock()

    async def get_or_load(self, key: str, loader: Callable[[], Awaitable[Any]]) -> Any:
        """
        Return a cached value for ``key`` or compute and store it via ``loader``.

        Args:
            key: Namespaced cache key.
            loader: Async callable producing the value on a miss.

        Returns:
            The cached or freshly loaded value.

        Raises:
            Exception: Whatever ``loader`` raises (nothing is cached on failure).
        """
        if self.ttl <= 0:
            return await loader()

        async with self._lock:
            entry = self._store.get(key)
            if entry is not None and entry[0] > time.monotonic():
                _log.debug("schema cache hit: %s", key)
                return entry[1]

        # Load outside the lock so DB I/O never blocks other cache users.
        value = await loader()
        async with self._lock:
            self._store[key] = (time.monotonic() + self.ttl, value)
        _log.debug("schema cache store: %s", key)
        return value

    async def invalidate(self) -> None:
        """Drop every cached entry (called after any schema-changing write)."""
        async with self._lock:
            n = len(self._store)
            self._store.clear()
        if n:
            _log.info("schema cache invalidated (%d entries cleared)", n)

    async def invalidate_table(self, table_name: str) -> None:
        """
        Drop cached entries for one table plus any database-wide entries.

        Args:
            table_name: The table whose entries should be evicted.
        """
        prefix = f"table:{table_name}:"
        async with self._lock:
            keys = [k for k in self._store if k.startswith(prefix) or k.startswith("schema:")]
            for k in keys:
                del self._store[k]
        if keys:
            _log.info("schema cache invalidated for table %r (%d entries)", table_name, len(keys))


_cache: SchemaCache | None = None
_cache_init_lock = asyncio.Lock()


async def get_schema_cache() -> SchemaCache:
    """
    Return the process-wide SchemaCache, creating it from settings on first use.

    Returns:
        The singleton SchemaCache instance.
    """
    global _cache
    if _cache is None:
        async with _cache_init_lock:
            if _cache is None:
                from app.config.settings import get_settings

                _cache = SchemaCache(float(get_settings().schema_cache_ttl_seconds))
    return _cache


def reset_cache_for_tests() -> None:
    """Clear the singleton cache (tests only)."""
    global _cache
    _cache = None
