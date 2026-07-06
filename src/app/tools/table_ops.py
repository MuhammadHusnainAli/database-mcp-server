"""
Table-level operations (DDL): create, rename, truncate, and drop a table.

Every method is gated by MCP_ENABLE_DDL. The destructive ones (rename, truncate,
drop) require a confirmation token equal to the table name, and all of them
invalidate the schema cache afterwards so subsequent reads reflect the change.
"""

from typing import Any

from app.tools.connection import execute_write
from app.tools.excluded_tables import assert_table_not_excluded
from app.tools.sql_base import SqlOperations


class TableOperations(SqlOperations):
    """Create / rename / truncate / drop tables with DDL guardrails."""

    async def create_table(
        self, table_name: str, columns: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """
        Create a new table from a column spec (requires MCP_ENABLE_DDL=true).

        Each column entry supports: name, type (allow-listed), nullable (bool),
        primary_key (bool), auto_increment (bool).

        Args:
            table_name: Name of the table to create (must not already exist).
            columns: Non-empty list of column-spec dicts.

        Returns:
            Dict describing the created table.

        Raises:
            ValueError: DDL disabled, invalid names/type, empty/duplicate table,
                or a malformed column spec.
        """
        s = self.settings()
        self.assert_ddl_enabled(s)
        t = self.validate_identifier(table_name, "table")
        assert_table_not_excluded(t, s.excluded_tables)
        if await self.table_exists(t):
            raise ValueError(f"Table {t!r} already exists.")
        if not columns:
            raise ValueError("columns must contain at least one column definition.")
        defs: list[str] = []
        pks: list[str] = []
        for col in columns:
            name = self.validate_identifier(str(col["name"]), "column")
            ctype = self.validate_column_type(str(col["type"]))
            piece = f"`{name}` {ctype} {'NULL' if col.get('nullable', True) else 'NOT NULL'}"
            if col.get("auto_increment"):
                piece += " AUTO_INCREMENT"
            defs.append(piece)
            if col.get("primary_key"):
                pks.append(name)
        if pks:
            defs.append("PRIMARY KEY (" + ", ".join(f"`{p}`" for p in pks) + ")")
        sql = f"CREATE TABLE `{t}` (" + ", ".join(defs) + ")"
        await execute_write(sql)
        await self.invalidate_all()
        return {"table": t, "created": True, "column_count": len(columns)}

    async def rename_table(
        self, table_name: str, new_name: str, confirm: str
    ) -> dict[str, Any]:
        """
        Rename a table (requires MCP_ENABLE_DDL=true).

        ``confirm`` must equal the current table name.

        Args:
            table_name: Existing table name (also the required confirm token).
            new_name: New table name (must not already exist or be excluded).
            confirm: Must equal table_name.

        Returns:
            Dict describing the change.

        Raises:
            ValueError: DDL disabled, invalid names, duplicate/excluded target,
                or bad confirm.
        """
        s = self.settings()
        self.assert_ddl_enabled(s)
        t = await self.require_existing_table(table_name)
        new = self.validate_identifier(new_name, "table")
        assert_table_not_excluded(new, s.excluded_tables)
        self.assert_confirmation(confirm, t)
        if await self.table_exists(new):
            raise ValueError(f"Table {new!r} already exists.")
        await execute_write(f"RENAME TABLE `{t}` TO `{new}`")
        await self.invalidate_all()
        return {"renamed_table": {"from": t, "to": new}}

    async def truncate_table(self, table_name: str, confirm: str) -> dict[str, Any]:
        """
        Remove all rows via TRUNCATE (requires MCP_ENABLE_DDL=true).

        ``confirm`` must equal the table name.

        Args:
            table_name: Target table (also the required confirm token).
            confirm: Must equal table_name.

        Returns:
            Dict status object.

        Raises:
            ValueError: DDL disabled, invalid/excluded/missing table, or bad confirm.
        """
        s = self.settings()
        self.assert_ddl_enabled(s)
        t = await self.require_existing_table(table_name)
        self.assert_confirmation(confirm, t)
        await execute_write(f"TRUNCATE TABLE `{t}`")
        await self.invalidate_table(t)
        return {"table": t, "truncated": True}

    async def drop_table(self, table_name: str, confirm: str) -> dict[str, Any]:
        """
        Drop a table entirely (requires MCP_ENABLE_DDL=true).

        ``confirm`` must equal the table name.

        Args:
            table_name: Target table (also the required confirm token).
            confirm: Must equal table_name.

        Returns:
            Dict status object.

        Raises:
            ValueError: DDL disabled, invalid/excluded/missing table, or bad confirm.
        """
        s = self.settings()
        self.assert_ddl_enabled(s)
        t = await self.require_existing_table(table_name)
        self.assert_confirmation(confirm, t)
        await execute_write(f"DROP TABLE `{t}`")
        await self.invalidate_all()
        return {"table": t, "dropped": True}
