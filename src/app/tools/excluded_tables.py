"""
Block access to configured private tables in user SQL and tool arguments.

Uses comment-normalized SQL, strips single-quoted string literals to reduce
false positives, then matches FROM / JOIN / comma-separated FROM list forms.
"""

import re

from app.tools.readonly_sql import _normalize_for_check

_SINGLE_QUOTED = re.compile(r"'(?:[^'\\]|\\.)*'")


def _strip_single_quoted_strings(sql: str) -> str:
    """
    Replace single-quoted string literals with a placeholder token.

    Args:
        sql: SQL after comment normalization.

    Returns:
        Same structure with literals replaced by empty quotes.

    Raises:
        None.
    """
    return _SINGLE_QUOTED.sub("''", sql)


def assert_table_not_excluded(table_name: str, excluded: frozenset[str]) -> None:
    """
    Reject a direct table name argument if it is in the exclusion set.

    Args:
        table_name: Validated bare table identifier.
        excluded: Lowercase excluded names from settings.

    Returns:
        None.

    Raises:
        ValueError: If the table is excluded.
    """
    if not excluded:
        return
    if table_name.strip().lower() in excluded:
        raise ValueError(f"Table {table_name!r} is excluded from MCP access")


def assert_sql_has_no_excluded_tables(sql: str, excluded: frozenset[str]) -> None:
    """
    Reject SELECT-style SQL that references an excluded table in FROM or JOIN.

    Covers backtick-quoted names, optional schema qualifiers, and comma-separated
    tables in a FROM list. Does not perform full SQL parsing; intended as a
    safety net alongside a read-only DB user.

    Args:
        sql: User SQL after read-only checks.
        excluded: Lowercase excluded table names.

    Returns:
        None.

    Raises:
        ValueError: If a reference to an excluded table is detected.
    """
    if not excluded:
        return

    normalized = _strip_single_quoted_strings(_normalize_for_check(sql))
    lower = normalized.lower()

    for name in excluded:
        if not name:
            continue
        escaped = re.escape(name)
        patterns = (
            rf"\bfrom\s+`{escaped}`",
            rf"\bjoin\s+`{escaped}`",
            rf"\bfrom\s+(?:`[^`]+`|\w+)\.`{escaped}`",
            rf"\bjoin\s+(?:`[^`]+`|\w+)\.`{escaped}`",
            rf"\bfrom\s+(?:\w+\.){escaped}\b",
            rf"\bjoin\s+(?:\w+\.){escaped}\b",
            rf"\bfrom\s+{escaped}\b",
            rf"\bjoin\s+{escaped}\b",
            rf",\s*`{escaped}`",
            rf",\s*(?:\w+\.)?{escaped}\b",
        )
        if any(re.search(p, lower) for p in patterns):
            raise ValueError(
                f"Query references excluded table {name!r}; MCP access is not allowed"
            )
