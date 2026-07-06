"""
Base class shared by every operation class (query / schema / row / column / table).

``SqlOperations`` holds the guardrails that must run before any statement:
stateless validation (identifiers, column types, WHERE clauses, confirmation
tokens), the write/DDL master-switch checks, and async database helpers
(existence checks, cache access/invalidation). Level-specific classes subclass
this so each tool inherits the same safety net and only adds the SQL it needs.

All database-touching methods are async so tool handlers never block the loop.
"""

import re
from typing import Any

from app.config.settings import Settings, get_settings
from app.tools.connection import fetch_scalar
from app.tools.excluded_tables import assert_table_not_excluded
from app.tools.schema_cache import SchemaCache, get_schema_cache

_IDENT = re.compile(r"^[A-Za-z0-9_]{1,64}$")

# Column types accepted by add_column / modify_column / create_table. Kept to a
# conservative set so callers cannot smuggle arbitrary DDL through a type string.
_ALLOWED_BASE_TYPES = frozenset(
    {
        "tinyint", "smallint", "mediumint", "int", "integer", "bigint",
        "decimal", "numeric", "float", "double", "bit", "boolean", "bool",
        "char", "varchar", "tinytext", "text", "mediumtext", "longtext",
        "date", "datetime", "timestamp", "time", "year", "json",
        "binary", "varbinary", "blob",
    }
)

# e.g. "VARCHAR(255)", "int unsigned", "decimal(10,2)", "datetime"
_COLUMN_TYPE = re.compile(
    r"^([A-Za-z]+)(\s*\(\s*\d+\s*(?:,\s*\d+\s*)?\))?(\s+unsigned)?$",
    re.IGNORECASE,
)


class SqlOperations:
    """Shared guardrails and async DB helpers for all operation classes."""

    # ── stateless validation (safe to call without a DB connection) ──────────

    @staticmethod
    def validate_identifier(name: str, kind: str = "identifier") -> str:
        """
        Validate and return a bare table/column identifier safe for backticks.

        Args:
            name: Candidate identifier.
            kind: Label for error messages ("table", "column", ...).

        Returns:
            The stripped identifier.

        Raises:
            ValueError: If not letters/digits/underscore (max 64 chars).
        """
        n = name.strip()
        if not _IDENT.match(n):
            raise ValueError(
                f"Invalid {kind} name {name!r}: use only letters, digits, and underscores (max 64)."
            )
        return n

    @staticmethod
    def validate_column_type(column_type: str) -> str:
        """
        Validate a column-type expression against the allow-list.

        Accepts a base type with optional length/precision and optional
        ``unsigned``, e.g. ``VARCHAR(255)``, ``INT UNSIGNED``, ``DECIMAL(10,2)``.

        Args:
            column_type: Type expression supplied by the caller.

        Returns:
            The normalized (stripped) type string.

        Raises:
            ValueError: If malformed or the base type is not allowed.
        """
        t = column_type.strip()
        m = _COLUMN_TYPE.match(t)
        if not m:
            raise ValueError(
                f"Invalid column type {column_type!r}: expected forms like 'INT', "
                "'VARCHAR(255)', 'DECIMAL(10,2)', or 'INT UNSIGNED'."
            )
        base = m.group(1).lower()
        if base not in _ALLOWED_BASE_TYPES:
            raise ValueError(
                f"Column type {base!r} is not allowed. Permitted base types: "
                f"{', '.join(sorted(_ALLOWED_BASE_TYPES))}."
            )
        return t

    @staticmethod
    def assert_where_present(where: str) -> str:
        """
        Require a non-empty, non-tautological WHERE clause (no semicolons).

        Args:
            where: Caller-supplied WHERE body (without the WHERE keyword).

        Returns:
            The stripped clause.

        Raises:
            ValueError: If empty, a tautology, or containing a semicolon.
        """
        w = where.strip()
        if not w:
            raise ValueError(
                "A non-empty WHERE clause is required for update/delete to avoid "
                "affecting every row. Pass an explicit condition."
            )
        collapsed = re.sub(r"\s+", "", w).lower().rstrip(";")
        if collapsed in {"1=1", "true", "1", "1=1or1=1"}:
            raise ValueError("Refusing a tautological WHERE clause; pass a real condition.")
        if ";" in w:
            raise ValueError("WHERE clause must not contain a semicolon.")
        return w

    @staticmethod
    def assert_confirmation(confirm: str, expected: str) -> None:
        """
        Require a destructive op to echo back an expected confirmation token.

        Args:
            confirm: Token supplied by the caller.
            expected: Token the caller must match (usually the target name).

        Raises:
            ValueError: If the token does not match exactly.
        """
        if confirm.strip() != expected:
            raise ValueError(
                f"Confirmation required: pass confirm={expected!r} to authorize this "
                "destructive operation."
            )

    @staticmethod
    def assert_writes_enabled(settings: Settings) -> None:
        """
        Require MCP_ENABLE_WRITES for DML operations.

        Raises:
            ValueError: If writes are disabled.
        """
        if not settings.enable_writes:
            raise ValueError(
                "Write operations are disabled. Set MCP_ENABLE_WRITES=true to allow "
                "insert/update/delete tools."
            )

    @staticmethod
    def assert_ddl_enabled(settings: Settings) -> None:
        """
        Require MCP_ENABLE_DDL for structural operations.

        Raises:
            ValueError: If DDL is disabled.
        """
        if not settings.enable_ddl:
            raise ValueError(
                "DDL operations are disabled. Set MCP_ENABLE_DDL=true to allow "
                "drop/alter/create/truncate tools."
            )

    # ── async database helpers ───────────────────────────────────────────────

    def settings(self) -> Settings:
        """Return the current process settings."""
        return get_settings()

    async def cache(self) -> SchemaCache:
        """Return the shared schema cache."""
        return await get_schema_cache()

    async def table_exists(self, table_name: str) -> bool:
        """Return True if ``table_name`` is a base table in the current database."""
        n = await fetch_scalar(
            """
            SELECT COUNT(*) FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s
            """,
            (table_name,),
        )
        return bool(n)

    async def column_exists(self, table_name: str, column_name: str) -> bool:
        """Return True if ``column_name`` exists on ``table_name``."""
        n = await fetch_scalar(
            """
            SELECT COUNT(*) FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND COLUMN_NAME = %s
            """,
            (table_name, column_name),
        )
        return bool(n)

    async def require_existing_table(self, table_name: str) -> str:
        """
        Validate a table name, reject excluded tables, and confirm it exists.

        Args:
            table_name: User-supplied table identifier.

        Returns:
            The validated table name.

        Raises:
            ValueError: If invalid, excluded, or absent from the database.
        """
        t = self.validate_identifier(table_name, "table")
        assert_table_not_excluded(t, self.settings().excluded_tables)
        if not await self.table_exists(t):
            raise ValueError(f"Table {t!r} does not exist in the current database.")
        return t

    async def invalidate_all(self) -> None:
        """Clear the whole schema cache (after create/rename/drop table)."""
        await (await self.cache()).invalidate()

    async def invalidate_table(self, table_name: str) -> None:
        """Clear cached entries for one table plus database-wide entries."""
        await (await self.cache()).invalidate_table(table_name)


def json_default(value: Any) -> str:
    """Fallback JSON serializer for non-native values (e.g. datetimes)."""
    return str(value)
