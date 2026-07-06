"""
MCP prompt templates for the read-only MySQL server.

Prompt text is stored in prompts/markdown/*.md and loaded at registration time.
Prompts with dynamic arguments use {placeholder} substitution via str.format_map.
"""

from pathlib import Path

from mcp.server.fastmcp import FastMCP

_MD_DIR = Path(__file__).resolve().parent / "markdown"


def _load(name: str, **kwargs: object) -> str:
    text = (_MD_DIR / f"{name}.md").read_text(encoding="utf-8").strip()
    return text.format_map(kwargs) if kwargs else text


def register_prompts(mcp: FastMCP) -> None:
    """
    Attach all prompt templates to the FastMCP server instance.

    Args:
        mcp: The FastMCP server receiving @mcp.prompt definitions.
    """

    @mcp.prompt()
    def explore_database() -> str:
        """First-run orientation: discover every table and build an initial picture of the database."""
        return _load("explore_database")

    @mcp.prompt()
    def analyze_table(table_name: str) -> str:
        """
        Deep-dive a single table: schema, samples, cardinality, nulls, key types.

        Args:
            table_name: The exact table name to analyse (case-insensitive in MySQL).
        """
        return _load("analyze_table", table_name=table_name)

    @mcp.prompt()
    def run_query(question: str, table_hint: str = "") -> str:
        """
        Translate a plain-English question into a safe SELECT query and run it.

        Args:
            question:   The question to answer in plain English.
            table_hint: Optional table names the user thinks are relevant, comma-separated.
        """
        hint_section = (
            f"\nThe user believes the answer involves these tables: {table_hint}\n"
            if table_hint.strip()
            else ""
        )
        return _load("run_query", question=question, hint_section=hint_section)

    @mcp.prompt()
    def full_schema_review() -> str:
        """Load the complete database schema and produce a human-readable reference document."""
        return _load("full_schema_review")

    @mcp.prompt()
    def find_relationships() -> str:
        """Map every foreign key relationship and produce an entity-relationship overview."""
        return _load("find_relationships")

    @mcp.prompt()
    def row_counts_and_stats() -> str:
        """Count rows in every visible table and surface the largest, emptiest, and fastest-growing tables."""
        return _load("row_counts_and_stats")

    @mcp.prompt()
    def debug_data_issue(issue_description: str) -> str:
        """
        Systematically investigate a reported data quality or consistency problem.

        Args:
            issue_description: Plain-English description of the data problem.
        """
        return _load("debug_data_issue", issue_description=issue_description)

    @mcp.prompt()
    def summarize_activity(period_days: int = 30) -> str:
        """
        Summarise recent user and content activity across the platform.

        Args:
            period_days: Number of days to look back (default 30).
        """
        return _load("summarize_activity", period_days=period_days)
