"""
MCP tools for read-only MySQL access (information_schema + guarded SELECT).

Handlers are async (asyncmy + asyncio) so database I/O does not block the event
loop. Per-tool rate limits use a sliding window (see app.tools.rate_limit).
"""

import json
import re
from typing import Any

from mcp.server.fastmcp import FastMCP

from app.config.settings import Settings, get_settings
from app.tools.connection import fetch_all, fetch_many
from app.tools.excluded_tables import (
    assert_sql_has_no_excluded_tables,
    assert_table_not_excluded,
)
from app.tools.rate_limit import acquire_tool_slot
from app.tools.readonly_sql import assert_read_only_sql

_TABLE_NAME = re.compile(r"^[A-Za-z0-9_]{1,64}$")
_COL_NAME = re.compile(r"^[A-Za-z0-9_]+$")


def _json(data: Any) -> str:
    """
    Serialize data to indented JSON for MCP text responses.

    Args:
        data: Any JSON-serializable structure (datetimes via default=str).

    Returns:
        Pretty-printed JSON string.

    Raises:
        TypeError: If a value cannot be serialized even with default=str.
    """
    return json.dumps(data, indent=2, default=str)


def _validate_table_name(table_name: str) -> str:
    """
    Normalize and validate a table name for safe backtick quoting.

    Args:
        table_name: User-supplied identifier.

    Returns:
        Stripped valid name.

    Raises:
        ValueError: If pattern does not allow the name.
    """
    name = table_name.strip()
    if not _TABLE_NAME.match(name):
        raise ValueError(
            "Invalid table_name: use only letters, digits, and underscores (max 64 chars)."
        )
    return name


async def _run_limited_select(sql: str, max_rows: int | None) -> str:
    """
    Run validated read-only SQL and return JSON with rows and truncation flag.

    Args:
        sql: Single SELECT-style statement.
        max_rows: Row cap; None uses default_row_limit from settings (clamped to max_query_rows).

    Returns:
        JSON string with keys: rows, row_count, truncated.

    Raises:
        ValueError: If SQL fails validation or limits are invalid.
        asyncmy.Error: On database errors.
    """
    s = get_settings()
    assert_read_only_sql(sql)
    assert_sql_has_no_excluded_tables(sql, s.excluded_tables)

    base_limit = max_rows if max_rows is not None else s.default_row_limit
    if base_limit < 1:
        raise ValueError("max_rows must be >= 1")
    limit = min(base_limit, s.max_query_rows)

    rows = await fetch_many(sql, limit)
    return _json({"rows": rows, "row_count": len(rows), "truncated": len(rows) >= limit})


def _schema_exclusion_sql(s: Settings) -> tuple[str, tuple[Any, ...]]:
    """
    Build information_schema COLUMNS query with optional NOT IN and LIMIT.

    Args:
        s: Loaded settings.

    Returns:
        SQL string and parameter tuple for execute.
    """
    base = """
            SELECT
              TABLE_NAME AS table_name,
              COLUMN_NAME AS column_name,
              COLUMN_TYPE AS column_type,
              IS_NULLABLE AS is_nullable,
              COLUMN_KEY AS column_key,
              COLUMN_DEFAULT AS column_default,
              EXTRA AS extra,
              ORDINAL_POSITION AS ordinal_position
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
            """
    names = s.excluded_tables_for_sql
    if names:
        ph = ",".join(["%s"] * len(names))
        sql = (
            base
            + f" AND TABLE_NAME NOT IN ({ph}) ORDER BY TABLE_NAME, ORDINAL_POSITION LIMIT %s"
        )
        return sql, (*names, s.max_schema_rows)
    sql = base + " ORDER BY TABLE_NAME, ORDINAL_POSITION LIMIT %s"
    return sql, (s.max_schema_rows,)


def register_tools(mcp: FastMCP) -> None:
    """
    Register all database tools on the FastMCP server.

    Args:
        mcp: Server instance receiving @mcp.tool definitions.

    Returns:
        None.

    Raises:
        None at registration time.
    """

    @mcp.tool()
    async def get_table_names() -> str:
        """
        List base tables in the connected database (exclusions and cap applied).

        Tables in MYSQL_EXCLUDED_TABLES are omitted. At most MCP_MAX_TABLES_LIST
        names are returned, alphabetically.

        Returns:
            JSON array of table name strings.

        Raises:
            ValueError: If rate limited.
            asyncmy.Error: On query failure.
        """
        await acquire_tool_slot("get_table_names")
        s = get_settings()
        rows = await fetch_all(
            """
            SELECT TABLE_NAME AS name
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE'
            ORDER BY TABLE_NAME
            """
        )
        names = [r["name"] for r in rows if r["name"].lower() not in s.excluded_tables]
        return _json(names[: s.max_tables_list])

    @mcp.tool()
    async def explore_table(table_name: str, sample_limit: int = 10) -> str:
        """
        Show column metadata (capped) and sample rows for one allowed table.

        Args:
            table_name: Unqualified table name (alphanumeric and underscore).
            sample_limit: Rows to fetch; must be between 1 and MCP_MAX_SAMPLE_ROWS.

        Returns:
            JSON object with table, columns, sample_rows.

        Raises:
            ValueError: Invalid name, excluded table, sample_limit, or rate limit.
            asyncmy.Error: On query failure.
        """
        await acquire_tool_slot("explore_table")
        s = get_settings()
        t = _validate_table_name(table_name)
        assert_table_not_excluded(t, s.excluded_tables)

        if sample_limit < 1 or sample_limit > s.max_sample_rows:
            raise ValueError(
                f"sample_limit must be between 1 and {s.max_sample_rows} (MCP_MAX_SAMPLE_ROWS)"
            )

        columns = await fetch_all(
            """
            SELECT
              COLUMN_NAME AS name,
              COLUMN_TYPE AS column_type,
              IS_NULLABLE AS is_nullable,
              COLUMN_KEY AS column_key,
              COLUMN_DEFAULT AS column_default,
              EXTRA AS extra,
              ORDINAL_POSITION AS ordinal_position
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s
            ORDER BY ORDINAL_POSITION
            LIMIT %s
            """,
            (t, s.max_columns_per_table),
        )

        col_names = [c["name"] for c in columns]
        for n in col_names:
            if not _COL_NAME.match(n):
                raise ValueError(f"Unexpected column name from metadata: {n!r}")

        if not col_names:
            sample_rows: list[dict[str, Any]] = []
        else:
            cols_sql = ",".join(f"`{n}`" for n in col_names)
            sample_rows = await fetch_many(
                f"SELECT {cols_sql} FROM `{t}` LIMIT %s",
                sample_limit,
                (sample_limit,),
            )

        return _json({"table": t, "columns": columns, "sample_rows": sample_rows})

    @mcp.tool()
    async def get_full_schema() -> str:
        """
        Export column metadata (capped) for non-excluded tables only.

        At most MCP_MAX_SCHEMA_ROWS rows are returned from information_schema.

        Returns:
            JSON array of column metadata rows.

        Raises:
            ValueError: If rate limited.
            asyncmy.Error: On query failure.
        """
        await acquire_tool_slot("get_full_schema")
        s = get_settings()
        sql, params = _schema_exclusion_sql(s)
        rows = await fetch_all(sql, params)
        return _json(rows)

    @mcp.tool()
    async def run_select_query(sql: str, max_rows: int | None = None) -> str:
        """
        Execute one guarded SELECT (or WITH / EXPLAIN SELECT) with row caps.

        Cannot reference MYSQL_EXCLUDED_TABLES. Fetch size is capped by
        MCP_MAX_QUERY_ROWS even if max_rows is higher.

        Args:
            sql: Single read-only statement.
            max_rows: Optional row cap (defaults to MCP_DEFAULT_ROW_LIMIT).

        Returns:
            JSON with rows, row_count, truncated.

        Raises:
            ValueError: Validation, exclusion, or rate limit errors.
            asyncmy.Error: Execution errors.
        """
        await acquire_tool_slot("run_select_query")
        return await _run_limited_select(sql, max_rows)

    @mcp.tool()
    async def run_raw_query(sql: str, max_rows: int | None = None) -> str:
        """
        Same execution path as run_select_query (joins, aggregates, one statement).

        Args:
            sql: Single read-only statement.
            max_rows: Optional row cap.

        Returns:
            JSON with rows, row_count, truncated.

        Raises:
            ValueError: Validation, exclusion, or rate limit errors.
            asyncmy.Error: Execution errors.
        """
        await acquire_tool_slot("run_raw_query")
        return await _run_limited_select(sql, max_rows)
