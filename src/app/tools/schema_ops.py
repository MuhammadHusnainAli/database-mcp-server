"""
Read-only schema-introspection operations plus cache management.

Structural reads (create statement, indexes, foreign keys, sizes) are served
through the TTL cache; ``count_rows`` reflects live data and is never cached.
All results are plain data structures; the tool layer serializes them to JSON.
"""

from typing import Any

from app.tools.connection import fetch_all, fetch_scalar
from app.tools.excluded_tables import (
    assert_sql_has_no_excluded_tables,
    assert_table_not_excluded,
)
from app.tools.sql_base import SqlOperations


class SchemaOperations(SqlOperations):
    """Cached schema introspection and cache invalidation."""

    async def get_table_schema(self, table_name: str) -> dict[str, Any]:
        """
        Return the CREATE statement and column metadata for one table (cached).

        Args:
            table_name: Unqualified table name.

        Returns:
            Dict with table, columns, create_statement.

        Raises:
            ValueError: Invalid/excluded/missing table.
        """
        s = self.settings()
        t = self.validate_identifier(table_name, "table")
        assert_table_not_excluded(t, s.excluded_tables)
        cache = await self.cache()

        async def _load() -> dict[str, Any]:
            if not await self.table_exists(t):
                raise ValueError(f"Table {t!r} does not exist in the current database.")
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
            created = await fetch_all(f"SHOW CREATE TABLE `{t}`")
            ddl = created[0].get("Create Table") if created else None
            return {"table": t, "columns": columns, "create_statement": ddl}

        return await cache.get_or_load(f"table:{t}:schema", _load)

    async def get_table_indexes(self, table_name: str) -> list[dict[str, Any]]:
        """
        List indexes/keys for one table (cached).

        Args:
            table_name: Unqualified table name.

        Returns:
            List of index rows.

        Raises:
            ValueError: Invalid/excluded/missing table.
        """
        s = self.settings()
        t = self.validate_identifier(table_name, "table")
        assert_table_not_excluded(t, s.excluded_tables)
        cache = await self.cache()

        async def _load() -> list[dict[str, Any]]:
            if not await self.table_exists(t):
                raise ValueError(f"Table {t!r} does not exist in the current database.")
            return await fetch_all(
                """
                SELECT
                  INDEX_NAME AS index_name,
                  NON_UNIQUE AS non_unique,
                  SEQ_IN_INDEX AS seq_in_index,
                  COLUMN_NAME AS column_name,
                  INDEX_TYPE AS index_type
                FROM information_schema.STATISTICS
                WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s
                ORDER BY INDEX_NAME, SEQ_IN_INDEX
                """,
                (t,),
            )

        return await cache.get_or_load(f"table:{t}:indexes", _load)

    async def get_foreign_keys(self, table_name: str | None = None) -> list[dict[str, Any]]:
        """
        List foreign-key relationships for one table or the whole database (cached).

        Args:
            table_name: Optional table to scope to; None returns all FKs.

        Returns:
            List of FK rows (relationships touching an excluded table are hidden).

        Raises:
            ValueError: Invalid/excluded/missing table when table_name is given.
        """
        s = self.settings()
        if table_name is not None:
            t = await self.require_existing_table(table_name)
            key = f"table:{t}:fks"
        else:
            t = None
            key = "schema:fks"
        cache = await self.cache()

        async def _load() -> list[dict[str, Any]]:
            base = """
                SELECT
                  TABLE_NAME AS table_name,
                  COLUMN_NAME AS column_name,
                  CONSTRAINT_NAME AS constraint_name,
                  REFERENCED_TABLE_NAME AS referenced_table,
                  REFERENCED_COLUMN_NAME AS referenced_column
                FROM information_schema.KEY_COLUMN_USAGE
                WHERE TABLE_SCHEMA = DATABASE() AND REFERENCED_TABLE_NAME IS NOT NULL
                """
            if t is not None:
                rows = await fetch_all(base + " AND TABLE_NAME = %s ORDER BY CONSTRAINT_NAME", (t,))
            else:
                rows = await fetch_all(base + " ORDER BY TABLE_NAME, CONSTRAINT_NAME")
            return [
                r
                for r in rows
                if str(r["table_name"]).lower() not in s.excluded_tables
                and str(r["referenced_table"]).lower() not in s.excluded_tables
            ]

        return await cache.get_or_load(key, _load)

    async def count_rows(self, table_name: str, where: str | None = None) -> dict[str, Any]:
        """
        Return the exact row count of a table, optionally filtered (not cached).

        Args:
            table_name: Unqualified table name.
            where: Optional WHERE body (without the keyword); no semicolons.

        Returns:
            Dict with table and row_count.

        Raises:
            ValueError: Invalid/excluded/missing table or unsafe WHERE.
        """
        s = self.settings()
        t = await self.require_existing_table(table_name)
        sql = f"SELECT COUNT(*) FROM `{t}`"
        if where and where.strip():
            w = where.strip()
            if ";" in w:
                raise ValueError("WHERE clause must not contain a semicolon.")
            assert_sql_has_no_excluded_tables(f"FROM `{t}` WHERE {w}", s.excluded_tables)
            sql += f" WHERE {w}"
        n = await fetch_scalar(sql)
        return {"table": t, "row_count": int(n or 0)}

    async def get_database_stats(self) -> list[dict[str, Any]]:
        """Report per-table size and estimated rows for non-excluded tables (cached)."""
        s = self.settings()
        cache = await self.cache()

        async def _load() -> list[dict[str, Any]]:
            rows = await fetch_all(
                """
                SELECT
                  TABLE_NAME AS table_name,
                  ENGINE AS engine,
                  TABLE_ROWS AS estimated_rows,
                  DATA_LENGTH AS data_bytes,
                  INDEX_LENGTH AS index_bytes,
                  (DATA_LENGTH + INDEX_LENGTH) AS total_bytes
                FROM information_schema.TABLES
                WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE'
                ORDER BY total_bytes DESC
                """
            )
            return [r for r in rows if str(r["table_name"]).lower() not in s.excluded_tables]

        return await cache.get_or_load("schema:stats", _load)

    async def search_columns(self, pattern: str) -> list[dict[str, Any]]:
        """
        Find tables/columns whose name matches a SQL LIKE pattern.

        Args:
            pattern: Search text (1..64 chars); bare words become ``%word%``.

        Returns:
            List of matches (table_name, column_name, column_type).

        Raises:
            ValueError: If the pattern is empty or too long.
        """
        s = self.settings()
        p = pattern.strip()
        if not p or len(p) > 64:
            raise ValueError("pattern must be 1..64 characters")
        like = p if ("%" in p or "_" in p) else f"%{p}%"
        rows = await fetch_all(
            """
            SELECT TABLE_NAME AS table_name, COLUMN_NAME AS column_name, COLUMN_TYPE AS column_type
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND (COLUMN_NAME LIKE %s OR TABLE_NAME LIKE %s)
            ORDER BY TABLE_NAME, ORDINAL_POSITION
            LIMIT %s
            """,
            (like, like, s.max_schema_rows),
        )
        return [r for r in rows if str(r["table_name"]).lower() not in s.excluded_tables]

    async def refresh_schema_cache(self) -> dict[str, Any]:
        """Clear the schema cache so the next read reloads fresh."""
        await self.invalidate_all()
        return {"status": "schema cache cleared"}
