"""
Read-only query operations: table listing, table exploration, full schema dump,
and guarded SELECT / raw read-only execution.

These mirror the server's original read-only surface, now expressed as async
methods on a single class so they share the base guardrails and cache helpers.
"""

from typing import Any

from app.config.settings import Settings
from app.tools.connection import fetch_all, fetch_many
from app.tools.excluded_tables import (
    assert_sql_has_no_excluded_tables,
    assert_table_not_excluded,
)
from app.tools.readonly_sql import assert_read_only_sql
from app.tools.sql_base import SqlOperations

_COL_NAME_OK = SqlOperations.validate_identifier  # reuse identifier validation


class QueryOperations(SqlOperations):
    """Read-only listing, exploration, schema, and SELECT execution."""

    def _schema_exclusion_sql(self, s: Settings) -> tuple[str, tuple[Any, ...]]:
        """
        Build the information_schema COLUMNS query with optional NOT IN and LIMIT.

        Args:
            s: Loaded settings.

        Returns:
            SQL string and parameter tuple.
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
            sql = base + (
                f" AND TABLE_NAME NOT IN ({ph}) ORDER BY TABLE_NAME, ORDINAL_POSITION LIMIT %s"
            )
            return sql, (*names, s.max_schema_rows)
        return base + " ORDER BY TABLE_NAME, ORDINAL_POSITION LIMIT %s", (s.max_schema_rows,)

    async def _run_limited_select(self, sql: str, max_rows: int | None) -> dict[str, Any]:
        """
        Run validated read-only SQL and return rows plus a truncation flag.

        Args:
            sql: Single SELECT-style statement.
            max_rows: Row cap; None uses default_row_limit (clamped to max_query_rows).

        Returns:
            Dict with keys: rows, row_count, truncated.

        Raises:
            ValueError: If SQL fails validation or limits are invalid.
        """
        s = self.settings()
        assert_read_only_sql(sql)
        assert_sql_has_no_excluded_tables(sql, s.excluded_tables)

        base_limit = max_rows if max_rows is not None else s.default_row_limit
        if base_limit < 1:
            raise ValueError("max_rows must be >= 1")
        limit = min(base_limit, s.max_query_rows)

        rows = await fetch_many(sql, limit)
        return {"rows": rows, "row_count": len(rows), "truncated": len(rows) >= limit}

    async def get_table_names(self) -> list[str]:
        """List non-excluded base tables (capped), reading through the cache."""
        s = self.settings()
        cache = await self.cache()

        async def _load() -> list[dict[str, Any]]:
            return await fetch_all(
                """
                SELECT TABLE_NAME AS name
                FROM information_schema.TABLES
                WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE'
                ORDER BY TABLE_NAME
                """
            )

        rows = await cache.get_or_load("schema:table_names", _load)
        names = [r["name"] for r in rows if r["name"].lower() not in s.excluded_tables]
        return names[: s.max_tables_list]

    async def explore_table(self, table_name: str, sample_limit: int = 10) -> dict[str, Any]:
        """
        Return column metadata (capped) and sample rows for one allowed table.

        Args:
            table_name: Unqualified table name.
            sample_limit: Rows to fetch; 1..MCP_MAX_SAMPLE_ROWS.

        Returns:
            Dict with table, columns, sample_rows.

        Raises:
            ValueError: Invalid name, excluded table, or bad sample_limit.
        """
        s = self.settings()
        t = self.validate_identifier(table_name, "table")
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
            _COL_NAME_OK(n, "column")  # metadata sanity check

        if not col_names:
            sample_rows: list[dict[str, Any]] = []
        else:
            cols_sql = ",".join(f"`{n}`" for n in col_names)
            sample_rows = await fetch_many(
                f"SELECT {cols_sql} FROM `{t}` LIMIT %s", sample_limit, (sample_limit,)
            )
        return {"table": t, "columns": columns, "sample_rows": sample_rows}

    async def get_full_schema(self) -> list[dict[str, Any]]:
        """Export column metadata (capped) for non-excluded tables, cached."""
        s = self.settings()
        cache = await self.cache()

        async def _load() -> list[dict[str, Any]]:
            sql, params = self._schema_exclusion_sql(s)
            return await fetch_all(sql, params)

        return await cache.get_or_load("schema:full", _load)

    async def run_select_query(self, sql: str, max_rows: int | None = None) -> dict[str, Any]:
        """Execute one guarded SELECT / WITH / EXPLAIN SELECT with row caps."""
        return await self._run_limited_select(sql, max_rows)

    async def run_raw_query(self, sql: str, max_rows: int | None = None) -> dict[str, Any]:
        """Same guarded read-only execution path as run_select_query."""
        return await self._run_limited_select(sql, max_rows)
