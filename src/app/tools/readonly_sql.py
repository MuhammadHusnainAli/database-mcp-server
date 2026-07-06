"""
Read-only SQL guard for user-supplied statements.

Strips comments, enforces a single statement, blocks risky keywords, and
requires an allowed leading construct (SELECT, WITH, or EXPLAIN …).
"""

import re

_DANGEROUS = re.compile(
    r"\b("
    r"INSERT|UPDATE|DELETE|MERGE|REPLACE|TRUNCATE|DROP|ALTER|CREATE|RENAME|GRANT|REVOKE|"
    r"CALL|DO\b|EXECUTE|PREPARE|DEALLOCATE|LOCK|UNLOCK|SET\s+GLOBAL|SET\s+PERSIST|"
    r"LOAD\s+DATA|INTO\s+OUTFILE|INTO\s+DUMPFILE|LOAD_FILE|BENCHMARK|SLEEP\s*\("
    r")\b",
    re.IGNORECASE | re.DOTALL,
)

_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)


def _strip_sql_comments(sql: str) -> str:
    """
    Remove /* */ block comments and -- line comments.

    Args:
        sql: Raw SQL possibly containing comments.

    Returns:
        SQL with those comment forms replaced or truncated per line.

    Raises:
        None.
    """
    s = _BLOCK_COMMENT.sub(" ", sql)
    lines = []
    for line in s.splitlines():
        i = 0
        out = []
        while i < len(line):
            if i < len(line) - 1 and line[i : i + 2] == "--":
                break
            out.append(line[i])
            i += 1
        lines.append("".join(out))
    return "\n".join(lines)


def _normalize_for_check(sql: str) -> str:
    """
    Collapse whitespace after comment stripping.

    Args:
        sql: SQL string.

    Returns:
        Single-space-normalized string.

    Raises:
        None.
    """
    return " ".join(_strip_sql_comments(sql).split())


def assert_read_only_sql(sql: str) -> None:
    """
    Validate that sql is a single read-only statement.

    Rules:
        Exactly one non-empty statement (no internal semicolons).
        No disallowed keywords (DML, DDL, outfile, etc.).
        Must begin with SELECT, WITH, or EXPLAIN (with SELECT/WITH present).

    Args:
        sql: User-provided SQL for run_select_query / run_raw_query paths.

    Returns:
        None.

    Raises:
        ValueError: If any rule is violated.
    """
    raw = sql.strip()
    if not raw:
        raise ValueError("SQL must not be empty")

    semicolon_parts = [p.strip() for p in raw.split(";") if p.strip()]
    if len(semicolon_parts) != 1:
        raise ValueError("Exactly one SQL statement is allowed (no multiple statements).")

    normalized = _normalize_for_check(semicolon_parts[0])
    if not normalized:
        raise ValueError("SQL is empty after removing comments")

    if _DANGEROUS.search(normalized):
        raise ValueError("Statement contains disallowed keywords for read-only access")

    upper = normalized.upper()
    allowed = upper.startswith("SELECT") or upper.startswith("WITH") or (
        upper.startswith("EXPLAIN") and ("SELECT" in upper or "WITH" in upper)
    )
    if not allowed:
        raise ValueError("Only SELECT, WITH … SELECT, or EXPLAIN SELECT-style statements are allowed")
