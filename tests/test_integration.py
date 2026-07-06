"""
End-to-end tests that run every tool against a real MySQL instance.

By default this targets the throwaway container documented in the repo test
notes (127.0.0.1:13306, user mcp / testdb). Override with MCP_TEST_* env vars.
If the database is unreachable the whole module is skipped rather than failed.
"""

import json
import os

# Point Settings at the test database BEFORE any app import reads settings.
os.environ.setdefault("MYSQL_HOST", os.environ.get("MCP_TEST_HOST", "127.0.0.1"))
os.environ.setdefault("MYSQL_PORT", os.environ.get("MCP_TEST_PORT", "13306"))
os.environ.setdefault("MYSQL_USER", os.environ.get("MCP_TEST_USER", "mcp"))
os.environ.setdefault("MYSQL_PASSWORD", os.environ.get("MCP_TEST_PASSWORD", "mcppass"))
os.environ.setdefault("MYSQL_DATABASE", os.environ.get("MCP_TEST_DB", "testdb"))
os.environ.setdefault("MYSQL_QUERY_TIMEOUT_SECONDS", "30")
os.environ.setdefault("MCP_DEFAULT_ROW_LIMIT", "100")
os.environ.setdefault("MCP_MAX_SAMPLE_ROWS", "50")
os.environ.setdefault("MCP_MAX_QUERY_ROWS", "500")
os.environ.setdefault("MCP_MAX_TABLES_LIST", "200")
os.environ.setdefault("MCP_MAX_SCHEMA_ROWS", "5000")
os.environ.setdefault("MCP_MAX_COLUMNS_PER_TABLE", "64")
os.environ.setdefault("MYSQL_EXCLUDED_TABLES", "")
os.environ.setdefault("MCP_API_KEY", "")
os.environ.setdefault("MCP_RATE_LIMIT_MAX_CALLS", "0")  # disable rate limiting in tests
os.environ.setdefault("MCP_RATE_LIMIT_WINDOW_SECONDS", "60")
os.environ.setdefault("MCP_ENABLE_WRITES", "true")
os.environ.setdefault("MCP_ENABLE_DDL", "true")
os.environ.setdefault("MCP_MAX_AFFECTED_ROWS", "1000")
os.environ.setdefault("MCP_SCHEMA_CACHE_TTL_SECONDS", "60")

import asyncio  # noqa: E402

import pytest  # noqa: E402

import app.tools as tools_mod  # noqa: E402
from app.config.settings import get_settings  # noqa: E402
from app.config.tool_config import ToolConfig  # noqa: E402
from app.tools import register_tools  # noqa: E402
from app.tools.connection import (  # noqa: E402
    close_pool,
    execute_write,
    execute_write_capped,
    fetch_scalar,
    init_pool,
)
from app.tools.schema_cache import reset_cache_for_tests  # noqa: E402

TEST_TABLE = "mcp_e2e_tmp"
TEST_TABLE2 = "mcp_e2e_tmp2"


class _StubMCP:
    """Captures the tool handlers register_tools() attaches, keyed by name."""

    def __init__(self):
        self.funcs = {}

    def tool(self):
        def deco(fn):
            self.funcs[fn.__name__] = fn
            return fn

        return deco


def _collect_tools(monkeypatch):
    # Register every tool regardless of enable_tools.yml so we can test them all.
    monkeypatch.setattr(tools_mod, "get_tool_config", lambda: ToolConfig(default=True))
    stub = _StubMCP()
    register_tools(stub)
    return stub.funcs


async def _cleanup(t):
    for name in (TEST_TABLE, TEST_TABLE2):
        try:
            await execute_write(f"DROP TABLE IF EXISTS `{name}`")
        except Exception:
            pass


def test_all_tools_end_to_end(monkeypatch):
    get_settings.cache_clear()
    reset_cache_for_tests()
    funcs = _collect_tools(monkeypatch)

    async def _run():
        try:
            await init_pool()
        except Exception as e:  # DB not available -> skip, don't fail
            pytest.skip(f"test MySQL not reachable: {e}")

        async def call(name, **kw):
            return json.loads(await funcs[name](**kw))

        try:
            await _cleanup(TEST_TABLE)

            # ---- Group A: read-only introspection ----
            names = await call("get_table_names")
            assert "users" in names

            schema = await call("get_table_schema", table_name="users")
            assert schema["table"] == "users"
            assert "CREATE TABLE" in (schema["create_statement"] or "")
            assert any(c["name"] == "email" for c in schema["columns"])

            idx = await call("get_table_indexes", table_name="users")
            assert any(r["index_name"] == "PRIMARY" for r in idx)

            fks = await call("get_foreign_keys", table_name="users")
            assert any(r["referenced_table"] == "roles" for r in fks)

            cnt = await call("count_rows", table_name="users")
            assert isinstance(cnt["row_count"], int)
            cnt_f = await call("count_rows", table_name="users", where="is_active = 1")
            assert cnt_f["row_count"] <= cnt["row_count"]

            stats = await call("get_database_stats")
            assert any(r["table_name"] == "users" for r in stats)

            found = await call("search_columns", pattern="email")
            assert any(r["column_name"] == "email" for r in found)

            full = await call("get_full_schema")
            assert isinstance(full, list) and full

            assert (await call("refresh_schema_cache"))["status"] == "schema cache cleared"

            # ---- Group C: DDL create + alter (also proves cache invalidation) ----
            created = await call(
                "create_table",
                table_name=TEST_TABLE,
                columns=[
                    {"name": "id", "type": "INT", "primary_key": True,
                     "auto_increment": True, "nullable": False},
                    {"name": "label", "type": "VARCHAR(50)"},
                ],
            )
            assert created["created"] is True
            # get_table_names must now include the new table -> cache was invalidated
            assert TEST_TABLE in await call("get_table_names")

            await call("add_column", table_name=TEST_TABLE, column_name="note",
                       column_type="VARCHAR(100)")
            sch2 = await call("get_table_schema", table_name=TEST_TABLE)
            assert any(c["name"] == "note" for c in sch2["columns"])

            await call("rename_column", table_name=TEST_TABLE, old_name="note",
                       new_name="remark")
            await call("modify_column", table_name=TEST_TABLE, column_name="remark",
                       new_type="TEXT")
            sch3 = await call("get_table_schema", table_name=TEST_TABLE)
            assert any(c["name"] == "remark" for c in sch3["columns"])

            # ---- Group B: DML insert / update / delete ----
            ins = await call("insert_row", table_name=TEST_TABLE, values={"label": "alpha"})
            assert ins["inserted"] == 1
            await call("insert_row", table_name=TEST_TABLE, values={"label": "beta"})
            await call("insert_row", table_name=TEST_TABLE, values={"label": "alpha"})

            upd = await call("update_rows", table_name=TEST_TABLE,
                             values={"label": "gamma"}, where="label = %s",
                             confirm=TEST_TABLE, params=["alpha"])
            assert upd["updated"] == 2

            deleted = await call("delete_rows", table_name=TEST_TABLE,
                                 where="label = %s", confirm=TEST_TABLE, params=["beta"])
            assert deleted["deleted"] == 1

            remaining = await call("count_rows", table_name=TEST_TABLE)
            assert remaining["row_count"] == 2

            # ---- Safety: bad confirm token is rejected ----
            with pytest.raises(ValueError):
                await funcs["delete_rows"](table_name=TEST_TABLE, where="1=1",
                                           confirm="wrong")
            with pytest.raises(ValueError):
                await funcs["update_rows"](table_name=TEST_TABLE, values={"label": "x"},
                                           where="label = %s", confirm="nope", params=["gamma"])

            # ---- Safety: affected-row cap rolls back ----
            before = (await call("count_rows", table_name=TEST_TABLE))["row_count"]
            with pytest.raises(ValueError):
                await execute_write_capped(
                    f"UPDATE `{TEST_TABLE}` SET label = 'capped'", (), 1
                )
            after = await fetch_scalar(
                f"SELECT COUNT(*) FROM `{TEST_TABLE}` WHERE label = 'capped'"
            )
            assert int(after or 0) == 0  # rolled back, nothing changed
            assert (await call("count_rows", table_name=TEST_TABLE))["row_count"] == before

            # ---- Group C: drop column / rename / truncate / drop table ----
            await call("drop_column", table_name=TEST_TABLE, column_name="remark",
                       confirm="remark")
            sch4 = await call("get_table_schema", table_name=TEST_TABLE)
            assert not any(c["name"] == "remark" for c in sch4["columns"])

            await call("rename_table", table_name=TEST_TABLE, new_name=TEST_TABLE2,
                       confirm=TEST_TABLE)
            assert TEST_TABLE2 in await call("get_table_names")

            await call("truncate_table", table_name=TEST_TABLE2, confirm=TEST_TABLE2)
            assert (await call("count_rows", table_name=TEST_TABLE2))["row_count"] == 0

            await call("drop_table", table_name=TEST_TABLE2, confirm=TEST_TABLE2)
            assert TEST_TABLE2 not in await call("get_table_names")
        finally:
            await _cleanup(TEST_TABLE)
            await close_pool()

    asyncio.run(_run())
