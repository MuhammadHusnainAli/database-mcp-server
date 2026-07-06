"""
Application settings: MySQL, MCP limits, and excluded tables from .env.

All limit and timeout variables listed below are required in the environment
(or in a loaded .env file). MYSQL_EXCLUDED_TABLES may be empty.
"""

import re
from functools import lru_cache
from pathlib import Path
from typing import Self

from dotenv import load_dotenv
from pydantic import Field, computed_field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_APP_DIR = Path(__file__).resolve().parent.parent
_SRC_DIR = _APP_DIR.parent
_REPO_ROOT = _SRC_DIR.parent


class Settings(BaseSettings):
    """
    Pydantic settings for the MCP server and MySQL client.

    Every value is loaded from the environment (.env) — there are no code
    defaults. All of the following variables must be present or Settings
    construction raises pydantic.ValidationError at start-up:

        MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE
        MYSQL_QUERY_TIMEOUT_SECONDS
        MYSQL_EXCLUDED_TABLES (may be empty: no exclusions)
        MCP_DEFAULT_ROW_LIMIT, MCP_MAX_SAMPLE_ROWS, MCP_MAX_QUERY_ROWS
        MCP_MAX_TABLES_LIST, MCP_MAX_SCHEMA_ROWS, MCP_MAX_COLUMNS_PER_TABLE
        MCP_API_KEY (may be empty: HTTP auth disabled)
        MCP_RATE_LIMIT_MAX_CALLS, MCP_RATE_LIMIT_WINDOW_SECONDS
        MCP_ENABLE_WRITES, MCP_ENABLE_DDL
        MCP_MAX_AFFECTED_ROWS, MCP_SCHEMA_CACHE_TTL_SECONDS

    Copy .env.example to .env and fill in every value.

    Attributes:
        excluded_tables: Normalized lowercase table names blocked from every tool.
    """

    model_config = SettingsConfigDict(
        env_file_encoding="utf-8",
        extra="forbid",
        case_sensitive=True,
    )

    # Every value is loaded from the environment (.env). There are no code
    # defaults: each variable below must be present in the environment or a
    # loaded .env file, or Settings construction fails at start-up. Copy
    # .env.example to .env and fill it in.

    mysql_host: str = Field(validation_alias="MYSQL_HOST")
    mysql_port: int = Field(validation_alias="MYSQL_PORT")
    mysql_user: str = Field(validation_alias="MYSQL_USER")
    mysql_password: str = Field(validation_alias="MYSQL_PASSWORD")
    mysql_database: str = Field(validation_alias="MYSQL_DATABASE")

    query_timeout_seconds: int = Field(validation_alias="MYSQL_QUERY_TIMEOUT_SECONDS")
    default_row_limit: int = Field(validation_alias="MCP_DEFAULT_ROW_LIMIT")
    max_sample_rows: int = Field(validation_alias="MCP_MAX_SAMPLE_ROWS")
    max_query_rows: int = Field(validation_alias="MCP_MAX_QUERY_ROWS")
    max_tables_list: int = Field(validation_alias="MCP_MAX_TABLES_LIST")
    max_schema_rows: int = Field(validation_alias="MCP_MAX_SCHEMA_ROWS")
    max_columns_per_table: int = Field(validation_alias="MCP_MAX_COLUMNS_PER_TABLE")

    excluded_tables_raw: str = Field(validation_alias="MYSQL_EXCLUDED_TABLES")

    mcp_api_key: str = Field(validation_alias="MCP_API_KEY")

    rate_limit_max_calls: int = Field(validation_alias="MCP_RATE_LIMIT_MAX_CALLS")
    rate_limit_window_seconds: int = Field(validation_alias="MCP_RATE_LIMIT_WINDOW_SECONDS")

    # Write / DDL master switches. Set both to false in .env to keep a fresh
    # install strictly read-only even if a write tool is enabled in enable_tools.yml.
    enable_writes: bool = Field(validation_alias="MCP_ENABLE_WRITES")
    enable_ddl: bool = Field(validation_alias="MCP_ENABLE_DDL")

    # Hard ceiling on rows a single UPDATE/DELETE may affect. The tool runs the
    # statement in a transaction and rolls back if this cap is exceeded.
    max_affected_rows: int = Field(validation_alias="MCP_MAX_AFFECTED_ROWS")

    # TTL for the schema-introspection cache (0 disables caching entirely).
    schema_cache_ttl_seconds: int = Field(validation_alias="MCP_SCHEMA_CACHE_TTL_SECONDS")

    @field_validator("rate_limit_max_calls")
    @classmethod
    def rate_limit_calls_non_negative(cls, v: int) -> int:
        """
        Allow 0 to disable per-tool rate limiting.

        Args:
            v: MCP_RATE_LIMIT_MAX_CALLS.

        Returns:
            Same value.

        Raises:
            ValueError: If negative.
        """
        if v < 0:
            raise ValueError("MCP_RATE_LIMIT_MAX_CALLS must be >= 0 (0 disables limiting)")
        return v

    @field_validator("rate_limit_window_seconds")
    @classmethod
    def rate_limit_window_positive_when_used(cls, v: int) -> int:
        """
        Window length in seconds; must be >= 1 when limiting is enabled.

        Args:
            v: MCP_RATE_LIMIT_WINDOW_SECONDS.

        Returns:
            Same value.

        Raises:
            ValueError: If below 1.
        """
        if v < 1:
            raise ValueError("MCP_RATE_LIMIT_WINDOW_SECONDS must be >= 1")
        return v

    @field_validator("max_affected_rows")
    @classmethod
    def max_affected_rows_positive(cls, v: int) -> int:
        """
        Require the UPDATE/DELETE affected-row cap to be at least 1.

        Args:
            v: MCP_MAX_AFFECTED_ROWS.

        Returns:
            Same value.

        Raises:
            ValueError: If below 1.
        """
        if v < 1:
            raise ValueError("MCP_MAX_AFFECTED_ROWS must be >= 1")
        return v

    @field_validator("schema_cache_ttl_seconds")
    @classmethod
    def schema_cache_ttl_non_negative(cls, v: int) -> int:
        """
        Allow 0 (disables caching) or any positive TTL in seconds.

        Args:
            v: MCP_SCHEMA_CACHE_TTL_SECONDS.

        Returns:
            Same value.

        Raises:
            ValueError: If negative.
        """
        if v < 0:
            raise ValueError("MCP_SCHEMA_CACHE_TTL_SECONDS must be >= 0 (0 disables caching)")
        return v

    @field_validator("excluded_tables_raw")
    @classmethod
    def excluded_names_are_identifiers(cls, v: str) -> str:
        """
        Allow only safe MySQL identifier tokens in the exclusion list.

        Args:
            v: Raw comma-separated list from MYSQL_EXCLUDED_TABLES.

        Returns:
            Unchanged string.

        Raises:
            ValueError: If any non-empty segment is not alphanumeric plus underscore.
        """
        ident = re.compile(r"^[A-Za-z0-9_]{1,64}$")
        for part in v.replace("\n", ",").split(","):
            p = part.strip()
            if not p:
                continue
            if not ident.match(p):
                raise ValueError(
                    f"Invalid table name in MYSQL_EXCLUDED_TABLES (use letters, digits, underscore): {p!r}"
                )
        return v

    @field_validator("mysql_database")
    @classmethod
    def database_not_empty(cls, v: str) -> str:
        """
        Require a non-empty database name.

        Args:
            v: Raw MYSQL_DATABASE value.

        Returns:
            Stripped database name.

        Raises:
            ValueError: If empty or whitespace-only.
        """
        if not v or not v.strip():
            raise ValueError("MYSQL_DATABASE must be set to a non-empty database name")
        return v.strip()

    @field_validator(
        "query_timeout_seconds",
        "default_row_limit",
        "max_sample_rows",
        "max_query_rows",
        "max_tables_list",
        "max_schema_rows",
        "max_columns_per_table",
    )
    @classmethod
    def strictly_positive(cls, v: int) -> int:
        """
        Require integers >= 1 for all limit fields.

        Args:
            v: Parsed env integer.

        Returns:
            Same value if valid.

        Raises:
            ValueError: If below 1.
        """
        if v < 1:
            raise ValueError("Limit and timeout values must be >= 1")
        return v

    @field_validator("max_query_rows")
    @classmethod
    def max_query_rows_sane(cls, v: int) -> int:
        """
        Cap the absolute ceiling for row fetches (protects the DB server).

        Args:
            v: MCP_MAX_QUERY_ROWS from env.

        Returns:
            Validated value.

        Raises:
            ValueError: If above 100000.
        """
        if v > 100_000:
            raise ValueError("MCP_MAX_QUERY_ROWS must be <= 100000")
        return v

    @model_validator(mode="after")
    def default_row_within_max_query(self) -> Self:
        """
        Ensure default fetch size never exceeds the configured hard ceiling.

        Returns:
            Self.

        Raises:
            ValueError: If MCP_DEFAULT_ROW_LIMIT > MCP_MAX_QUERY_ROWS.
        """
        if self.default_row_limit > self.max_query_rows:
            raise ValueError(
                "MCP_DEFAULT_ROW_LIMIT must be less than or equal to MCP_MAX_QUERY_ROWS"
            )
        if self.max_sample_rows > self.max_query_rows:
            raise ValueError(
                "MCP_MAX_SAMPLE_ROWS must be less than or equal to MCP_MAX_QUERY_ROWS"
            )
        return self

    @computed_field
    @property
    def excluded_tables(self) -> frozenset[str]:
        """
        Lowercase table names used for case-insensitive access checks.

        Returns:
            Frozen set of lowercase names.
        """
        parts = (
            p.strip().lower()
            for p in self.excluded_tables_raw.replace("\n", ",").split(",")
        )
        return frozenset(p for p in parts if p)

    @computed_field
    @property
    def excluded_tables_for_sql(self) -> tuple[str, ...]:
        """
        Table names as entered in MYSQL_EXCLUDED_TABLES for SQL NOT IN clauses.

        Preserves casing so it matches how tables are stored in MySQL.

        Returns:
            Tuple of stripped names (non-empty segments only).
        """
        return tuple(
            p.strip()
            for p in self.excluded_tables_raw.replace("\n", ",").split(",")
            if p.strip()
        )


@lru_cache
def get_settings() -> Settings:
    """
    Return cached Settings after loading optional .env files.

    Search order (first wins per key via load_dotenv override=False):
        Repository root .env, src/.env, src/app/.env.

    Returns:
        Validated Settings instance.

    Raises:
        pydantic.ValidationError: If required env vars are missing or invalid.
    """
    for path in (
        _REPO_ROOT / ".env",
        _SRC_DIR / ".env",
        _APP_DIR / ".env",
    ):
        if path.is_file():
            load_dotenv(path, override=False)
    return Settings()
