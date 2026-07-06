"""
Async MySQL pool (asyncmy) tied to ``app.config.settings``.

Opened during FastMCP lifespan so tool handlers never block the event loop on
socket I/O. Closed on shutdown.
"""

import logging
from typing import Any

import asyncmy
from asyncmy.cursors import DictCursor

from app.config.settings import get_settings

_log = logging.getLogger("database-mcp-server.connection")

_pool: Any = None


def _require_pool() -> Any:
    if _pool is None:
        raise RuntimeError(
            "MySQL pool is not initialized; ensure FastMCP lifespan runs before handling tools."
        )
    return _pool


async def init_pool() -> None:
    """
    Create the connection pool from current settings.

    Raises:
        asyncmy.Error: On connection configuration errors.
    """
    global _pool
    if _pool is not None:
        return
    s = get_settings()
    _pool = await asyncmy.create_pool(
        host=s.mysql_host,
        port=s.mysql_port,
        user=s.mysql_user,
        password=s.mysql_password,
        db=s.mysql_database,
        charset="utf8mb4",
        autocommit=True,
        minsize=1,
        maxsize=10,
        connect_timeout=min(30, s.query_timeout_seconds),
        read_timeout=s.query_timeout_seconds,
    )


async def close_pool() -> None:
    """Close the pool and wait for connections to finish."""
    global _pool
    if _pool is None:
        return
    _pool.close()
    await _pool.wait_closed()
    _pool = None


async def fetch_all(sql: str, args: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
    """
    Execute one statement and return all rows as dicts.

    Args:
        sql: SQL with optional %s placeholders.
        args: Bind values.

    Raises:
        asyncmy.Error: On execution errors.
    """
    _log.debug("fetch_all: %s | args=%s", sql.strip(), args)
    pool = _require_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(cursor=DictCursor) as cur:
            await cur.execute(sql, args or ())
            rows = list(await cur.fetchall())
    _log.info("fetch_all returned %d rows", len(rows))
    return rows


async def fetch_many(sql: str, max_rows: int, args: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
    """
    Execute one statement and return at most ``max_rows`` rows.

    Args:
        sql: SQL with optional %s placeholders.
        max_rows: Upper bound for fetchmany.
        args: Bind values.

    Raises:
        asyncmy.Error: On execution errors.
    """
    _log.debug("fetch_many(max=%d): %s | args=%s", max_rows, sql.strip(), args)
    pool = _require_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(cursor=DictCursor) as cur:
            await cur.execute(sql, args or ())
            rows = list(await cur.fetchmany(max_rows))
    _log.info("fetch_many returned %d rows (cap=%d)", len(rows), max_rows)
    return rows
