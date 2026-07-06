"""
Row-level operations (DML): insert, update, and delete rows.

Every method here is gated by MCP_ENABLE_WRITES. Updates and deletes require a
non-empty WHERE clause, a confirmation token equal to the table name, and run
through the transactional row-cap path so an over-broad change is rolled back.
"""

from typing import Any

from app.tools.connection import execute_write, execute_write_capped
from app.tools.excluded_tables import assert_sql_has_no_excluded_tables
from app.tools.sql_base import SqlOperations


class RowOperations(SqlOperations):
    """Insert / update / delete rows with DML guardrails."""

    async def insert_row(self, table_name: str, values: dict[str, Any]) -> dict[str, Any]:
        """
        Insert one row (requires MCP_ENABLE_WRITES=true).

        Args:
            table_name: Target table.
            values: Column -> value mapping (values are bound as parameters).

        Returns:
            Dict with table and inserted row count.

        Raises:
            ValueError: Writes disabled, invalid/excluded/missing table, bad
                column name, or empty values.
        """
        s = self.settings()
        self.assert_writes_enabled(s)
        t = await self.require_existing_table(table_name)
        if not values:
            raise ValueError("values must contain at least one column.")
        cols = [self.validate_identifier(c, "column") for c in values]
        col_sql = ", ".join(f"`{c}`" for c in cols)
        placeholders = ", ".join(["%s"] * len(cols))
        sql = f"INSERT INTO `{t}` ({col_sql}) VALUES ({placeholders})"
        affected = await execute_write(sql, tuple(values.values()))
        return {"table": t, "inserted": affected}

    async def update_rows(
        self,
        table_name: str,
        values: dict[str, Any],
        where: str,
        confirm: str,
        params: list[Any] | None = None,
    ) -> dict[str, Any]:
        """
        Update rows matching a mandatory WHERE (requires MCP_ENABLE_WRITES).

        Runs in a transaction and rolls back if more than MCP_MAX_AFFECTED_ROWS
        rows would change. ``confirm`` must equal the table name.

        Args:
            table_name: Target table (also the required confirm token).
            values: Column -> new value mapping (bound as parameters).
            where: WHERE body without the keyword (bind with %s + params).
            confirm: Must equal table_name.
            params: Optional bind values for %s placeholders in ``where``.

        Returns:
            Dict with table and updated row count.

        Raises:
            ValueError: Writes disabled, bad confirm, missing/empty WHERE, empty
                values, or the row cap being exceeded.
        """
        s = self.settings()
        self.assert_writes_enabled(s)
        t = await self.require_existing_table(table_name)
        self.assert_confirmation(confirm, t)
        if not values:
            raise ValueError("values must contain at least one column to set.")
        w = self.assert_where_present(where)
        assert_sql_has_no_excluded_tables(f"FROM `{t}` WHERE {w}", s.excluded_tables)
        cols = [self.validate_identifier(c, "column") for c in values]
        set_sql = ", ".join(f"`{c}` = %s" for c in cols)
        sql = f"UPDATE `{t}` SET {set_sql} WHERE {w}"
        args = tuple(values.values()) + tuple(params or ())
        affected = await execute_write_capped(sql, args, s.max_affected_rows)
        return {"table": t, "updated": affected}

    async def delete_rows(
        self,
        table_name: str,
        where: str,
        confirm: str,
        params: list[Any] | None = None,
    ) -> dict[str, Any]:
        """
        Delete rows matching a mandatory WHERE (requires MCP_ENABLE_WRITES).

        Runs in a transaction and rolls back if more than MCP_MAX_AFFECTED_ROWS
        rows would be removed. ``confirm`` must equal the table name.

        Args:
            table_name: Target table (also the required confirm token).
            where: WHERE body without the keyword (bind with %s + params).
            confirm: Must equal table_name.
            params: Optional bind values for %s placeholders in ``where``.

        Returns:
            Dict with table and deleted row count.

        Raises:
            ValueError: Writes disabled, bad confirm, missing/empty WHERE, or the
                row cap being exceeded.
        """
        s = self.settings()
        self.assert_writes_enabled(s)
        t = await self.require_existing_table(table_name)
        self.assert_confirmation(confirm, t)
        w = self.assert_where_present(where)
        assert_sql_has_no_excluded_tables(f"FROM `{t}` WHERE {w}", s.excluded_tables)
        sql = f"DELETE FROM `{t}` WHERE {w}"
        affected = await execute_write_capped(sql, tuple(params or ()), s.max_affected_rows)
        return {"table": t, "deleted": affected}
