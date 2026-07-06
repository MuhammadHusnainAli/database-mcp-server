"""
Unit tests for the write/DDL guards, schema cache, and tool-config resolution.

These require no database connection.
"""

import asyncio
from types import SimpleNamespace

import pytest

from app.config.tool_config import ToolConfig, _coerce_name_list
from app.tools.schema_cache import SchemaCache
from app.tools.sql_base import SqlOperations

# The guardrails now live as static methods on the shared base class.
assert_confirmation = SqlOperations.assert_confirmation
assert_ddl_enabled = SqlOperations.assert_ddl_enabled
assert_where_present = SqlOperations.assert_where_present
assert_writes_enabled = SqlOperations.assert_writes_enabled
validate_column_type = SqlOperations.validate_column_type
validate_identifier = SqlOperations.validate_identifier


# ── write_sql identifier / type validation ──────────────────────────────────

def test_validate_identifier_accepts_plain_names():
    assert validate_identifier("users") == "users"
    assert validate_identifier("  user_profiles  ", "table") == "user_profiles"


@pytest.mark.parametrize("bad", ["", "a b", "users;", "`drop`", "a" * 65, "tbl-name"])
def test_validate_identifier_rejects_bad_names(bad):
    with pytest.raises(ValueError):
        validate_identifier(bad)


@pytest.mark.parametrize(
    "good", ["INT", "int unsigned", "VARCHAR(255)", "decimal(10,2)", "datetime", "JSON", "TEXT"]
)
def test_validate_column_type_accepts_allowed(good):
    assert validate_column_type(good)


@pytest.mark.parametrize(
    "bad",
    ["INT; DROP TABLE users", "VARCHAR(255) DEFAULT 'x'", "geometry", "enum('a','b')", "int(11) zerofill"],
)
def test_validate_column_type_rejects_disallowed(bad):
    with pytest.raises(ValueError):
        validate_column_type(bad)


# ── WHERE / confirmation / master switches ───────────────────────────────────

def test_assert_where_present_ok():
    assert assert_where_present(" id = 5 ") == "id = 5"


@pytest.mark.parametrize("bad", ["", "   ", "1=1", "TRUE", "id=5; DROP TABLE x"])
def test_assert_where_present_rejects(bad):
    with pytest.raises(ValueError):
        assert_where_present(bad)


def test_assert_confirmation():
    assert_confirmation("users", "users")  # no raise
    with pytest.raises(ValueError):
        assert_confirmation("wrong", "users")


def test_master_switches():
    with pytest.raises(ValueError):
        assert_writes_enabled(SimpleNamespace(enable_writes=False))
    assert_writes_enabled(SimpleNamespace(enable_writes=True))  # no raise
    with pytest.raises(ValueError):
        assert_ddl_enabled(SimpleNamespace(enable_ddl=False))
    assert_ddl_enabled(SimpleNamespace(enable_ddl=True))  # no raise


# ── tool_config resolution ───────────────────────────────────────────────────

def test_tool_config_resolution():
    assert ToolConfig(default=True).is_enabled("anything") is True
    assert ToolConfig(default=False).is_enabled("anything") is False
    assert ToolConfig(disable=["a"], tools={"a": True}).is_enabled("a") is False  # disable wins
    assert ToolConfig(enable=["a"]).is_enabled("a") is True
    assert ToolConfig(enable=["a"]).is_enabled("b") is False  # whitelist mode
    assert ToolConfig(enable=["a"], tools={"a": False}).is_enabled("a") is False  # tools > enable


def test_coerce_name_list():
    assert _coerce_name_list(None, "enable") == []
    assert _coerce_name_list([" a ", "b", ""], "enable") == ["a", "b"]
    with pytest.raises(ValueError):
        _coerce_name_list("nope", "enable")


# ── schema cache TTL behaviour ────────────────────────────────────────────────

def test_schema_cache_hits_and_invalidation():
    async def _run():
        calls = {"n": 0}

        async def loader():
            calls["n"] += 1
            return calls["n"]

        cache = SchemaCache(ttl=60)
        assert await cache.get_or_load("k", loader) == 1
        assert await cache.get_or_load("k", loader) == 1  # cached, loader not called again
        assert calls["n"] == 1
        await cache.invalidate()
        assert await cache.get_or_load("k", loader) == 2  # reloaded after invalidate
        assert calls["n"] == 2

    asyncio.run(_run())


def test_schema_cache_ttl_zero_disables():
    async def _run():
        calls = {"n": 0}

        async def loader():
            calls["n"] += 1
            return calls["n"]

        cache = SchemaCache(ttl=0)
        await cache.get_or_load("k", loader)
        await cache.get_or_load("k", loader)
        assert calls["n"] == 2  # never cached

    asyncio.run(_run())


def test_schema_cache_invalidate_table_scopes():
    async def _run():
        cache = SchemaCache(ttl=60)
        await cache.get_or_load("table:users:schema", lambda: _const("u"))
        await cache.get_or_load("table:posts:schema", lambda: _const("p"))
        await cache.get_or_load("schema:full", lambda: _const("f"))
        await cache.invalidate_table("users")
        # users entry + schema-wide entry dropped; posts entry survives
        reloaded = {"n": 0}

        async def loader():
            reloaded["n"] += 1
            return "reloaded"

        await cache.get_or_load("table:posts:schema", loader)
        assert reloaded["n"] == 0  # posts still cached
        await cache.get_or_load("table:users:schema", loader)
        assert reloaded["n"] == 1  # users had to reload

    asyncio.run(_run())


async def _const(v):
    return v
