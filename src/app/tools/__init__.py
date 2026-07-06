"""
MCP tool registration for the MySQL server.

The actual behaviour lives in level-isolated async operation classes:

    QueryOperations   (query_ops.py)   — read-only listing / exploration / SELECT
    SchemaOperations  (schema_ops.py)  — cached introspection + cache management
    RowOperations     (row_ops.py)     — DML: insert / update / delete rows
    ColumnOperations  (column_ops.py)  — DDL: add / drop / rename / modify column
    TableOperations   (table_ops.py)   — DDL: create / rename / truncate / drop table

This module only wires those methods to MCP tools: each thin wrapper applies the
per-tool rate limit, calls the async operation, and serializes the result to
JSON. Whether a wrapper is registered at all is decided by enable_tools.yml.
"""

import json
import logging
from collections.abc import Callable
from typing import Any

from mcp.server.fastmcp import FastMCP

from app.config.tool_config import get_tool_config
from app.tools.column_ops import ColumnOperations
from app.tools.query_ops import QueryOperations
from app.tools.rate_limit import acquire_tool_slot
from app.tools.row_ops import RowOperations
from app.tools.schema_ops import SchemaOperations
from app.tools.table_ops import TableOperations

_log = logging.getLogger("database-mcp-server")


def _json(data: Any) -> str:
    """Serialize a result to indented JSON for MCP text responses."""
    return json.dumps(data, indent=2, default=str)


def register_tools(mcp: FastMCP) -> None:
    """
    Register every MCP tool that is enabled in enable_tools.yml.

    Args:
        mcp: FastMCP server instance receiving @mcp.tool definitions.

    Returns:
        None.
    """
    cfg = get_tool_config()
    query_ops = QueryOperations()
    schema_ops = SchemaOperations()
    row_ops = RowOperations()
    column_ops = ColumnOperations()
    table_ops = TableOperations()

    _enabled: list[str] = []
    _skipped: list[str] = []

    def tool(fn: Callable[..., Any]) -> Callable[..., Any]:
        """Register ``fn`` as an MCP tool only if enabled in enable_tools.yml."""
        if cfg.is_enabled(fn.__name__):
            mcp.tool()(fn)
            _enabled.append(fn.__name__)
        else:
            _skipped.append(fn.__name__)
        return fn

    # ── Query (read-only) ────────────────────────────────────────────────────

    @tool
    async def get_table_names() -> str:
        """List base tables in the connected database (exclusions and cap applied)."""
        await acquire_tool_slot("get_table_names")
        return _json(await query_ops.get_table_names())

    @tool
    async def explore_table(table_name: str, sample_limit: int = 10) -> str:
        """Show column metadata (capped) and sample rows for one allowed table."""
        await acquire_tool_slot("explore_table")
        return _json(await query_ops.explore_table(table_name, sample_limit))

    @tool
    async def get_full_schema() -> str:
        """Export column metadata (capped) for non-excluded tables (cached)."""
        await acquire_tool_slot("get_full_schema")
        return _json(await query_ops.get_full_schema())

    @tool
    async def run_select_query(sql: str, max_rows: int | None = None) -> str:
        """Execute one guarded SELECT / WITH / EXPLAIN SELECT with row caps."""
        await acquire_tool_slot("run_select_query")
        return _json(await query_ops.run_select_query(sql, max_rows))

    @tool
    async def run_raw_query(sql: str, max_rows: int | None = None) -> str:
        """Same guarded read-only execution path as run_select_query."""
        await acquire_tool_slot("run_raw_query")
        return _json(await query_ops.run_raw_query(sql, max_rows))

    # ── Schema introspection (cached) ────────────────────────────────────────

    @tool
    async def get_table_schema(table_name: str) -> str:
        """Return the CREATE statement and column metadata for one table (cached)."""
        await acquire_tool_slot("get_table_schema")
        return _json(await schema_ops.get_table_schema(table_name))

    @tool
    async def get_table_indexes(table_name: str) -> str:
        """List indexes/keys for one table (cached)."""
        await acquire_tool_slot("get_table_indexes")
        return _json(await schema_ops.get_table_indexes(table_name))

    @tool
    async def get_foreign_keys(table_name: str | None = None) -> str:
        """List foreign-key relationships for one table or the whole database (cached)."""
        await acquire_tool_slot("get_foreign_keys")
        return _json(await schema_ops.get_foreign_keys(table_name))

    @tool
    async def count_rows(table_name: str, where: str | None = None) -> str:
        """Return the exact row count of a table, optionally filtered by WHERE."""
        await acquire_tool_slot("count_rows")
        return _json(await schema_ops.count_rows(table_name, where))

    @tool
    async def get_database_stats() -> str:
        """Report per-table size and estimated row counts for non-excluded tables (cached)."""
        await acquire_tool_slot("get_database_stats")
        return _json(await schema_ops.get_database_stats())

    @tool
    async def search_columns(pattern: str) -> str:
        """Find tables/columns whose name matches a SQL LIKE pattern."""
        await acquire_tool_slot("search_columns")
        return _json(await schema_ops.search_columns(pattern))

    @tool
    async def refresh_schema_cache() -> str:
        """Clear the schema-introspection cache so the next read reloads fresh."""
        await acquire_tool_slot("refresh_schema_cache")
        return _json(await schema_ops.refresh_schema_cache())

    # ── Row-level DML (require MCP_ENABLE_WRITES) ────────────────────────────

    @tool
    async def insert_row(table_name: str, values: dict[str, Any]) -> str:
        """Insert one parameter-bound row (requires MCP_ENABLE_WRITES=true)."""
        await acquire_tool_slot("insert_row")
        return _json(await row_ops.insert_row(table_name, values))

    @tool
    async def update_rows(
        table_name: str,
        values: dict[str, Any],
        where: str,
        confirm: str,
        params: list[Any] | None = None,
    ) -> str:
        """Update rows matching a mandatory WHERE (confirm token + row cap)."""
        await acquire_tool_slot("update_rows")
        return _json(await row_ops.update_rows(table_name, values, where, confirm, params))

    @tool
    async def delete_rows(
        table_name: str,
        where: str,
        confirm: str,
        params: list[Any] | None = None,
    ) -> str:
        """Delete rows matching a mandatory WHERE (confirm token + row cap)."""
        await acquire_tool_slot("delete_rows")
        return _json(await row_ops.delete_rows(table_name, where, confirm, params))

    # ── Column-level DDL (require MCP_ENABLE_DDL) ────────────────────────────

    @tool
    async def add_column(
        table_name: str,
        column_name: str,
        column_type: str,
        nullable: bool = True,
        default: Any = None,
    ) -> str:
        """Add a column to an existing table (requires MCP_ENABLE_DDL=true)."""
        await acquire_tool_slot("add_column")
        return _json(await column_ops.add_column(table_name, column_name, column_type, nullable, default))

    @tool
    async def drop_column(table_name: str, column_name: str, confirm: str) -> str:
        """Drop a column (requires MCP_ENABLE_DDL=true; confirm equals column name)."""
        await acquire_tool_slot("drop_column")
        return _json(await column_ops.drop_column(table_name, column_name, confirm))

    @tool
    async def rename_column(table_name: str, old_name: str, new_name: str) -> str:
        """Rename a column (MySQL 8+; requires MCP_ENABLE_DDL=true)."""
        await acquire_tool_slot("rename_column")
        return _json(await column_ops.rename_column(table_name, old_name, new_name))

    @tool
    async def modify_column(
        table_name: str, column_name: str, new_type: str, nullable: bool = True
    ) -> str:
        """Change a column's type/nullability (requires MCP_ENABLE_DDL=true)."""
        await acquire_tool_slot("modify_column")
        return _json(await column_ops.modify_column(table_name, column_name, new_type, nullable))

    # ── Table-level DDL (require MCP_ENABLE_DDL) ─────────────────────────────

    @tool
    async def create_table(table_name: str, columns: list[dict[str, Any]]) -> str:
        """Create a table from a validated column spec (requires MCP_ENABLE_DDL=true)."""
        await acquire_tool_slot("create_table")
        return _json(await table_ops.create_table(table_name, columns))

    @tool
    async def rename_table(table_name: str, new_name: str, confirm: str) -> str:
        """Rename a table (requires MCP_ENABLE_DDL=true; confirm equals table name)."""
        await acquire_tool_slot("rename_table")
        return _json(await table_ops.rename_table(table_name, new_name, confirm))

    @tool
    async def truncate_table(table_name: str, confirm: str) -> str:
        """Empty a table via TRUNCATE (requires MCP_ENABLE_DDL=true; confirm equals table name)."""
        await acquire_tool_slot("truncate_table")
        return _json(await table_ops.truncate_table(table_name, confirm))

    @tool
    async def drop_table(table_name: str, confirm: str) -> str:
        """Drop a table entirely (requires MCP_ENABLE_DDL=true; confirm equals table name)."""
        await acquire_tool_slot("drop_table")
        return _json(await table_ops.drop_table(table_name, confirm))

    _log.info(
        "Registered tools: %s%s",
        ", ".join(_enabled) or "(none)",
        f" | disabled via enable_tools.yml: {', '.join(_skipped)}" if _skipped else "",
    )
