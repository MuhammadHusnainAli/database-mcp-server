"""
Register MCP tools backed by the shared MySQL client.

Tools expose listing tables, sampling rows, schema introspection, and
read-only SQL execution for the database named in environment settings.
"""

from typing import Any

from app.config.settings import get_settings
from app.core.mysql_client import (
    execute_query,
    validate_read_only_query,
    validate_table_identifier,
)


def register_tools(mcp: Any) -> None:
    """
    Attach all database MCP tools to the given FastMCP instance.

    Each inner function is decorated with @mcp.tool(); docstrings on those
    functions become the tool descriptions shown to clients.

    Args:
        mcp: FastMCP server instance (or compatible object with .tool()).

    Returns:
        None.

    Raises:
        None directly; tool calls may raise ValueError or DB errors.
    """

    @mcp.tool()
    def get_table_names() -> list[str]:
        """
        List every base table in the configured MySQL schema.

        Queries information_schema for the database in MYSQL_DATABASE.

        Args:
            None.

        Returns:
            Sorted list of table name strings.

        Raises:
            pymysql.Error: If the query cannot be executed.
        """
        settings = get_settings()
        rows = execute_query(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = %s
            ORDER BY table_name
            """,
            (settings.mysql_database,),
        )
        return [row["table_name"] for row in rows]

    @mcp.tool()
    def explore_table(table_name: str, sample_limit: int = 5) -> dict[str, Any]:
        """
        Inspect one table: column definitions and a limited row sample.

        Validates the table name to avoid identifier injection, then runs
        SHOW COLUMNS and SELECT with LIMIT.

        Args:
            table_name: Unqualified table name in the current database.
            sample_limit: Maximum rows to return from SELECT (clamped 1–100).

        Returns:
            Dict with keys: table_name, sample_limit, columns, sample_rows.

        Raises:
            ValueError: If table_name is not a valid identifier.
            pymysql.Error: On database errors.
        """
        validate_table_identifier(table_name)
        sample_limit = max(1, min(sample_limit, 100))

        columns = execute_query(f"SHOW COLUMNS FROM `{table_name}`")
        rows = execute_query(f"SELECT * FROM `{table_name}` LIMIT {sample_limit}")
        return {
            "table_name": table_name,
            "sample_limit": sample_limit,
            "columns": columns,
            "sample_rows": rows,
        }

    @mcp.tool()
    def get_full_schema() -> dict[str, Any]:
        """
        Return column-level metadata for all tables in the configured database.

        Reads information_schema.columns ordered by table and ordinal position.

        Args:
            None.

        Returns:
            Dict with database name and a list of column metadata rows.

        Raises:
            pymysql.Error: If the query cannot be executed.
        """
        settings = get_settings()
        columns = execute_query(
            """
            SELECT
                table_name,
                column_name,
                column_type,
                is_nullable,
                column_default,
                column_key,
                extra,
                ordinal_position
            FROM information_schema.columns
            WHERE table_schema = %s
            ORDER BY table_name, ordinal_position
            """,
            (settings.mysql_database,),
        )
        return {"database": settings.mysql_database, "columns": columns}

    @mcp.tool()
    def run_select_query(query: str) -> list[dict[str, Any]]:
        """
        Run a single SELECT-style statement (including WITH … SELECT).

        Stricter than run_raw_query: only SELECT / WITH prefixes pass validation.

        Args:
            query: One SQL statement; must be SELECT-only after validation.

        Returns:
            Result rows as list of dicts.

        Raises:
            ValueError: If validation fails.
            pymysql.Error: On execution errors.
        """
        safe_query = validate_read_only_query(query, select_only=True)
        return execute_query(safe_query)

    @mcp.tool()
    def run_raw_query(query: str) -> list[dict[str, Any]]:
        """
        Run a single read-only statement with broader prefix allowance.

        Allows SHOW, DESCRIBE, EXPLAIN, etc., in addition to SELECT/WITH,
        still subject to token blocklist and single-statement rules.

        Args:
            query: One read-only SQL statement.

        Returns:
            Result rows as list of dicts.

        Raises:
            ValueError: If validation fails.
            pymysql.Error: On execution errors.
        """
        safe_query = validate_read_only_query(query, select_only=False)
        return execute_query(safe_query)
