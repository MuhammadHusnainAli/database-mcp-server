"""
Column-level operations (DDL): add, drop, rename, and modify a column.

Every method is gated by MCP_ENABLE_DDL, validates identifiers and any column
type against the allow-list, and invalidates the target table's cache entries
afterwards. Dropping a column additionally requires a confirmation token.
"""

from typing import Any

from app.tools.connection import execute_write
from app.tools.sql_base import SqlOperations


class ColumnOperations(SqlOperations):
    """Add / drop / rename / modify columns with DDL guardrails."""

    async def add_column(
        self,
        table_name: str,
        column_name: str,
        column_type: str,
        nullable: bool = True,
        default: Any = None,
    ) -> dict[str, Any]:
        """
        Add a column to an existing table (requires MCP_ENABLE_DDL=true).

        Args:
            table_name: Target table.
            column_name: New column name.
            column_type: Allow-listed type, e.g. VARCHAR(255), INT, DECIMAL(10,2).
            nullable: Whether the column allows NULL.
            default: Optional DEFAULT value (bound as a parameter).

        Returns:
            Dict describing the change.

        Raises:
            ValueError: DDL disabled, invalid names/type, or duplicate column.
        """
        s = self.settings()
        self.assert_ddl_enabled(s)
        t = await self.require_existing_table(table_name)
        c = self.validate_identifier(column_name, "column")
        ctype = self.validate_column_type(column_type)
        if await self.column_exists(t, c):
            raise ValueError(f"Column {c!r} already exists on table {t!r}.")
        null_sql = "NULL" if nullable else "NOT NULL"
        sql = f"ALTER TABLE `{t}` ADD COLUMN `{c}` {ctype} {null_sql}"
        args: tuple[Any, ...] = ()
        if default is not None:
            sql += " DEFAULT %s"
            args = (default,)
        await execute_write(sql, args)
        await self.invalidate_table(t)
        return {"table": t, "added_column": c, "column_type": ctype}

    async def drop_column(self, table_name: str, column_name: str, confirm: str) -> dict[str, Any]:
        """
        Drop a column (requires MCP_ENABLE_DDL=true).

        ``confirm`` must equal the column name to authorize this destructive change.

        Args:
            table_name: Target table.
            column_name: Column to drop (also the required confirm token).
            confirm: Must equal column_name.

        Returns:
            Dict describing the change.

        Raises:
            ValueError: DDL disabled, invalid names, missing column, or bad confirm.
        """
        s = self.settings()
        self.assert_ddl_enabled(s)
        t = await self.require_existing_table(table_name)
        c = self.validate_identifier(column_name, "column")
        if not await self.column_exists(t, c):
            raise ValueError(f"Column {c!r} does not exist on table {t!r}.")
        self.assert_confirmation(confirm, c)
        await execute_write(f"ALTER TABLE `{t}` DROP COLUMN `{c}`")
        await self.invalidate_table(t)
        return {"table": t, "dropped_column": c}

    async def rename_column(
        self, table_name: str, old_name: str, new_name: str
    ) -> dict[str, Any]:
        """
        Rename a column (MySQL 8+ RENAME COLUMN; requires MCP_ENABLE_DDL=true).

        Args:
            table_name: Target table.
            old_name: Existing column name.
            new_name: New column name (must not already exist).

        Returns:
            Dict describing the change.

        Raises:
            ValueError: DDL disabled, invalid names, or missing/duplicate column.
        """
        s = self.settings()
        self.assert_ddl_enabled(s)
        t = await self.require_existing_table(table_name)
        old = self.validate_identifier(old_name, "column")
        new = self.validate_identifier(new_name, "column")
        if not await self.column_exists(t, old):
            raise ValueError(f"Column {old!r} does not exist on table {t!r}.")
        if await self.column_exists(t, new):
            raise ValueError(f"Column {new!r} already exists on table {t!r}.")
        await execute_write(f"ALTER TABLE `{t}` RENAME COLUMN `{old}` TO `{new}`")
        await self.invalidate_table(t)
        return {"table": t, "renamed_column": {"from": old, "to": new}}

    async def modify_column(
        self, table_name: str, column_name: str, new_type: str, nullable: bool = True
    ) -> dict[str, Any]:
        """
        Change a column's type/nullability (requires MCP_ENABLE_DDL=true).

        Args:
            table_name: Target table.
            column_name: Existing column to modify.
            new_type: Allow-listed target type.
            nullable: Whether the column allows NULL after the change.

        Returns:
            Dict describing the change.

        Raises:
            ValueError: DDL disabled, invalid names/type, or missing column.
        """
        s = self.settings()
        self.assert_ddl_enabled(s)
        t = await self.require_existing_table(table_name)
        c = self.validate_identifier(column_name, "column")
        ctype = self.validate_column_type(new_type)
        if not await self.column_exists(t, c):
            raise ValueError(f"Column {c!r} does not exist on table {t!r}.")
        null_sql = "NULL" if nullable else "NOT NULL"
        await execute_write(f"ALTER TABLE `{t}` MODIFY COLUMN `{c}` {ctype} {null_sql}")
        await self.invalidate_table(t)
        return {"table": t, "modified_column": c, "new_type": ctype}
