# Read-only MySQL MCP server.
#
# Local dev (stdio):
#   cd src && mcp run app/main.py
#
# Docker — SSE (used by docker-compose):
#   docker compose up
#   MCP endpoint: http://localhost:8080/sse
#
# Docker — stdio (used by Claude Desktop / Claude Code):
#   docker run -i --rm --env-file .env database-mcp-server --transport stdio

# -----------------------------------------------------------------------------
# Stage 1: install dependencies into a virtualenv
# -----------------------------------------------------------------------------
FROM python:3.13-slim-bookworm AS deps

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

COPY pyproject.toml ./
COPY uv.lock ./

RUN uv sync --frozen --no-install-project --no-dev

# -----------------------------------------------------------------------------
# Stage 2: runtime image — venv + app source only
# -----------------------------------------------------------------------------
FROM python:3.13-slim-bookworm AS runtime

LABEL org.opencontainers.image.title="database-mcp-server" \
      org.opencontainers.image.description="Read-only MySQL MCP server (FastMCP). SSE by default in Docker; pass --transport stdio for Claude Desktop." \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app/src \
    PATH="/app/.venv/bin:${PATH}" \
    VIRTUAL_ENV=/app/.venv

RUN groupadd --gid 10001 mcp \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin mcp

WORKDIR /app

COPY --from=deps /app/.venv /app/.venv

COPY --chown=mcp:mcp src/ /app/src/

USER mcp
WORKDIR /app/src

ENTRYPOINT ["mcp", "run", "app/main.py"]

# Default transport for docker-compose (network-accessible SSE).
# Claude Desktop / Claude Code: override with --transport stdio
CMD ["--transport", "sse"]
