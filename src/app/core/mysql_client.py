"""
MySQL client helpers for the MCP server.

Provides:
    Query normalization and read-only validation.
    Context-managed connections using credentials from app.config.settings.
    A small helper to run parameterized queries and return row dicts.
"""

import re
from contextlib import contextmanager
from typing import Any, Generator

import pymysql
from pymysql.cursors import DictCursor

from app.config.settings import get_settings


READ_ONLY_PREFIXES = ("select", "with", "show", "describe", "desc", "explain")
BLOCKED_TOKENS = {
    "insert",
    "update",
    "delete",
    "drop",
    "truncate",
    "alter",
    "create",
    "rename",
    "replace",
    "grant",
    "revoke",
    "set",
    "call",
    "do",
    "load",
    "handler",
    "lock",
    "unlock",
}
IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def normalize_query(query: str) -> str:
    """
    Collapse SQL to a single line with comments removed.

    Strips block comments (/* ... */), line comments (-- and #), then
    normalizes whitespace. Used before token-based safety checks.

    Args:
        query: Raw SQL string from the user or tool.

    Returns:
        A single-space-separated, comment-free string.

    Raises:
        None.
    """
    compact = re.sub(r"/\*.*?\*/", " ", query, flags=re.DOTALL)
    compact = re.sub(r"--.*?$", " ", compact, flags=re.MULTILINE)
    compact = re.sub(r"#.*?$", " ", compact, flags=re.MULTILINE)
    return " ".join(compact.strip().split())


def validate_table_identifier(table_name: str) -> None:
    """
    Ensure a table name is safe for interpolation into backtick-quoted SQL.

    Only allows identifiers that match a conservative pattern (letters,
    digits, underscore; must start with letter or underscore).

    Args:
        table_name: Unqualified table name to validate.

    Returns:
        None.

    Raises:
        ValueError: If the name does not match the allowed pattern.
    """
    if not IDENTIFIER_PATTERN.match(table_name):
        raise ValueError("Invalid table name format")


def validate_read_only_query(query: str, select_only: bool = False) -> str:
    """
    Validate that a query is read-only and optionally SELECT-only.

    Normalizes the query, rejects multiple statements, scans tokens against
    a blocklist, and checks allowed statement prefixes.

    Args:
        query: SQL to validate.
        select_only: If True, only SELECT and WITH (CTE) openings are allowed.
            If False, SHOW, DESCRIBE, EXPLAIN, etc. are also allowed.

    Returns:
        Normalized SQL with a trailing semicolon removed if present.

    Raises:
        ValueError: If the query is empty, multi-statement, uses blocked
            tokens, or does not start with an allowed prefix.
    """
    normalized = normalize_query(query)
    if not normalized:
        raise ValueError("Query cannot be empty")

    lowered = normalized.lower()
    if ";" in lowered[:-1]:
        raise ValueError("Multiple statements are not allowed")

    tokens = re.findall(r"[a-zA-Z_]+", lowered)
    token_set = set(tokens)
    blocked = BLOCKED_TOKENS.intersection(token_set)
    if blocked:
        raise ValueError(f"Blocked non-read-only operation detected: {sorted(blocked)}")

    if select_only:
        if not (lowered.startswith("select ") or lowered.startswith("with ")):
            raise ValueError("Only SELECT queries are allowed")
    elif not lowered.startswith(READ_ONLY_PREFIXES):
        raise ValueError("Only read-only SQL is allowed")

    return normalized.rstrip(";")


@contextmanager
def mysql_connection() -> Generator[pymysql.connections.Connection, None, None]:
    """
    Open a MySQL connection from configured environment settings.

    Uses DictCursor for row dicts and autocommit=True. The connection is
    always closed when the context exits.

    Yields:
        pymysql.connections.Connection: Active connection.

    Raises:
        pymysql.Error: On connection failures.
        pydantic.ValidationError: If settings cannot be built from env.
    """
    s = get_settings()
    connection = pymysql.connect(
        host=s.mysql_host,
        port=s.mysql_port,
        user=s.mysql_user,
        password=s.mysql_password,
        database=s.mysql_database,
        connect_timeout=min(30, s.query_timeout_seconds),
        read_timeout=s.query_timeout_seconds,
        write_timeout=s.query_timeout_seconds,
        cursorclass=DictCursor,
        charset="utf8mb4",
        autocommit=True,
    )
    try:
        yield connection
    finally:
        connection.close()


def execute_query(
    query: str, params: tuple[Any, ...] | None = None
) -> list[dict[str, Any]]:
    """
    Run a single statement and return all rows as dictionaries.

    For statements with no result set (e.g. some edge cases), returns an
    empty list when cursor.description is None.

    Args:
        query: Parameterized SQL (use %s placeholders for MySQL).
        params: Values bound to placeholders; omit or use () if none.

    Returns:
        List of row mappings (column name to value).

    Raises:
        pymysql.Error: On execution or connection errors.
    """
    with mysql_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, params or ())
            if cursor.description is None:
                return []
            return list(cursor.fetchall())
