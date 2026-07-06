"""
MCP server entrypoint for read-only MySQL tools.

Transport behaviour
-------------------
stdio  — used by Claude Desktop / Claude Code / ``mcp dev``.
         No HTTP headers exist; Bearer auth is not applied.
         Access is controlled by who can execute the process.

SSE / streamable-HTTP — used by ``docker compose up`` and any HTTP client.
         Every request must carry ``Authorization: Bearer <MCP_API_KEY>``.
         The BearerAuthMiddleware enforces this before any tool runs.

Run from the repository root:

    uv run mcp run src/app/main.py          # stdio
    uv run mcp dev src/app/main.py          # inspector UI

Or from src/:

    cd src && mcp run app/main.py
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging
import sys
from pathlib import Path

_SRC_ROOT = Path(__file__).resolve().parent.parent
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stderr,
)
_log = logging.getLogger("database-mcp-server")

from mcp.server.fastmcp import FastMCP

from app.core.auth import BearerAuthMiddleware
from app.prompts import register_prompts
from app.tools import register_tools
from app.tools.connection import close_pool, init_pool


@asynccontextmanager
async def _server_lifespan(_app: FastMCP) -> AsyncIterator[None]:
    _log.info("Starting up — initialising MySQL pool")
    await init_pool()
    _log.info("MySQL pool ready")
    try:
        yield
    finally:
        _log.info("Shutting down — closing MySQL pool")
        await close_pool()
        _log.info("Pool closed")


mcp = FastMCP(
    name="database-mcp-server",
    instructions=(
        "Read-only access to the configured MySQL database. "
        "Tools list tables, describe schema, sample rows, and run SELECT-style queries only. "
        "Authentication is handled via the Authorization: Bearer <token> HTTP header — "
        "no api_key argument is needed in tool calls."
    ),
    lifespan=_server_lifespan,
)

register_tools(mcp)
register_prompts(mcp)

# ── Inject Bearer auth middleware into HTTP transports ────────────────────────
# Patches sse_app() and streamable_http_app() so BearerAuthMiddleware wraps
# every HTTP request. stdio transport is unaffected (no HTTP layer).

_orig_sse_app = mcp.sse_app
_orig_http_app = mcp.streamable_http_app


def _sse_app_with_auth(mount_path=None):
    app = _orig_sse_app(mount_path)
    app.add_middleware(BearerAuthMiddleware)
    return app


def _http_app_with_auth():
    app = _orig_http_app()
    app.add_middleware(BearerAuthMiddleware)
    return app


mcp.sse_app = _sse_app_with_auth
mcp.streamable_http_app = _http_app_with_auth
