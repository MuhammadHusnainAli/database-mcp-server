# Database MCP Server

A free, open-source, **read-only MySQL MCP server** that lets AI assistants (Claude, etc.) safely explore and query your MySQL database — without ever executing a write operation.

> **License:** MIT — free to use, modify, and distribute.

---

## What It Does

Connects your MySQL database to any MCP-compatible AI client. Which tools are exposed is fully controlled by [`enable_tools.yml`](#tool-exposure-enable_toolsyml); by default only the read-only tools are on.

**Read-only query tools**

| Tool | Description |
|---|---|
| `get_table_names` | Lists all tables in the configured database |
| `explore_table` | Returns column definitions + sample rows for any table |
| `get_full_schema` | Full schema dump — all tables, columns, types, and keys |
| `run_select_query` | Runs `SELECT` / `WITH … SELECT` statements only |
| `run_raw_query` | Broader read-only support: `SELECT`, `SHOW`, `DESCRIBE`, `EXPLAIN` |

**Read-only schema introspection** (results cached for `MCP_SCHEMA_CACHE_TTL_SECONDS`)

| Tool | Description |
|---|---|
| `get_table_schema` | `CREATE TABLE` statement + column metadata for one table |
| `get_table_indexes` | Indexes / keys for one table |
| `get_foreign_keys` | Foreign-key relationships (one table or the whole database) |
| `count_rows` | Exact row count, optionally filtered by a `WHERE` clause |
| `get_database_stats` | Per-table size and estimated row counts |
| `search_columns` | Find tables/columns whose name matches a `LIKE` pattern |
| `refresh_schema_cache` | Clear the schema cache so the next read reloads fresh |

**Write tools (DML)** — off by default; require `MCP_ENABLE_WRITES=true` **and** enabling in `enable_tools.yml`

| Tool | Description |
|---|---|
| `insert_row` | Insert one parameter-bound row |
| `update_rows` | Update rows (mandatory `WHERE`, confirm token, affected-row cap) |
| `delete_rows` | Delete rows (mandatory `WHERE`, confirm token, affected-row cap) |

**Structural tools (DDL)** — off by default; require `MCP_ENABLE_DDL=true` **and** enabling in `enable_tools.yml`

| Tool | Description |
|---|---|
| `create_table` | Create a table from a validated column spec |
| `add_column` / `drop_column` | Add or drop a column (drop needs a confirm token) |
| `rename_column` / `modify_column` | Rename a column or change its type/nullability |
| `rename_table` / `truncate_table` / `drop_table` | Rename, empty, or drop a table (each needs a confirm token) |

Every read query is validated before execution. Write and DDL tools are gated behind two independent switches (an env master flag **and** `enable_tools.yml`), reject excluded tables, validate identifiers and column types, require a `WHERE` clause for updates/deletes, and roll back any statement that would affect more than `MCP_MAX_AFFECTED_ROWS` rows. If you keep the defaults, the server stays strictly read-only.

All tools require an `api_key` argument — the server validates it against `MCP_API_KEY` from your `.env` before touching the database.

---

## Quick Start

### Option A — Docker Compose (recommended)

Spins up MySQL **and** the MCP server together. No local Python setup needed.

**1. Clone the repo**

```bash
git clone https://github.com/MuhammadHusnainAli/database-mcp-server.git
cd database-mcp-server
```

**2. Copy `.env.example` to `.env` and fill in your values**

```bash
cp .env.example .env
```

Open `.env` and set your credentials. The MySQL values already match the docker-compose service defaults — at minimum update `MYSQL_ROOT_PASSWORD`, `MYSQL_PASSWORD`, and `MCP_API_KEY`:

```bash
# Generate a secure API key
python -c "import secrets; print(secrets.token_hex(32))"
# Paste the output as MCP_API_KEY=<value> in .env
```

**3. Start everything**

```bash
docker compose up -d
```

| Service | URL / Port |
|---|---|
| MySQL | `127.0.0.1:8005` |
| MCP SSE server | `http://localhost:8001/sse` |

**4. Check logs**

```bash
docker compose logs -f mcp   # MCP server logs
docker compose logs -f db    # MySQL logs
```

**5. Tear down**

```bash
docker compose down          # keep data
docker compose down -v       # also delete the MySQL volume
```

---

### Option B — Local Development (uv)

**1. Prerequisites**

- Python 3.13+
- [uv](https://docs.astral.sh/uv/) package manager
- A running MySQL server (or start just the DB via docker compose)

**2. Clone & install**

```bash
git clone https://github.com/MuhammadHusnainAli/database-mcp-server.git
cd database-mcp-server
uv sync
```

**3. Start MySQL only**

```bash
docker compose up -d db      # MySQL on 127.0.0.1:8005
```

**4. Copy `.env.example` to `src/.env` and fill in your values**

```bash
cp .env.example src/.env
# edit src/.env — set MYSQL_PASSWORD, MYSQL_DATABASE, MCP_API_KEY
```

Generate an API key and add it:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
# MCP_API_KEY=<paste here> in src/.env
```

**5. Run the MCP server**

```bash
cd src
mcp run app/main.py
```

**6. Run the MCP Inspector (UI)**

```bash
cd ..   # back to repo root
CLIENT_PORT=8001 uv run mcp dev src/app/main.py
# Inspector UI: http://localhost:8001
```

See [MCP Inspector](#mcp-inspector) below for a standalone `npx` workflow and how to free busy ports.

---

## MCP Inspector

The [MCP Inspector](https://github.com/modelcontextprotocol/inspector) is a browser UI for calling this server's tools by hand — useful for verifying `enable_tools.yml`, testing write/DDL guards, and inspecting responses.

**1. Install it (once)**

```bash
# Global install (recommended)
npm install -g @modelcontextprotocol/inspector

# …or run it on demand without installing, via npx
npx @modelcontextprotocol/inspector --help
```

**2. Run it against this server**

```bash
# stdio transport — Inspector launches the server for you
npx @modelcontextprotocol/inspector uv run mcp run src/app/main.py

# …or point it at an already-running SSE server (docker compose up)
npx @modelcontextprotocol/inspector
# then in the UI choose "SSE" and enter http://localhost:8001/sse
# add header:  Authorization: Bearer <MCP_API_KEY>
```

The Inspector serves its UI on **port 6274** and a proxy on **port 6277** by default. Override with `CLIENT_PORT` / `SERVER_PORT`:

```bash
CLIENT_PORT=8080 SERVER_PORT=8081 npx @modelcontextprotocol/inspector uv run mcp run src/app/main.py
```

**3. Clear a busy port**

If startup fails with `EADDRINUSE`, free the port (6274 / 6277 for the Inspector, 8001 for the SSE server, 8005 for MySQL) first.

Ubuntu / Linux:

```bash
# by port, using fuser
fuser -k 6274/tcp

# …or with lsof
lsof -ti:6274 | xargs -r kill -9
```

macOS:

```bash
lsof -ti:6274 | xargs kill -9
```

Windows (PowerShell):

```powershell
Get-Process -Id (Get-NetTCPConnection -LocalPort 6274).OwningProcess | Stop-Process -Force
```

Windows (Command Prompt):

```bat
for /f "tokens=5" %a in ('netstat -ano ^| findstr :6274') do taskkill /PID %a /F
```

Replace `6274` with whichever port you need to free.

---

## Authentication

Authentication uses the standard **HTTP Bearer token** scheme — no `api_key` parameter on any tool.

| Transport | How auth works |
|---|---|
| **SSE / HTTP** (docker-compose) | Every request must include `Authorization: Bearer <MCP_API_KEY>` |
| **stdio** (Claude Desktop / `mcp dev`) | No HTTP layer — access is controlled by who can run the process |

**Generate a key:**

```bash
python -c "import secrets; print(secrets.token_hex(32))"
# or
openssl rand -hex 32
```

**Set it in `.env` / `src/.env`:**

```env
MCP_API_KEY=6edf553e2a4927f9430cff95d3abd3ef64aac0ebb79f8b2e87c0e0520c0009fe
```

**Connect with the token (SSE / HTTP clients):**

```bash
# curl example
curl -H "Authorization: Bearer <your_key>" http://localhost:8001/sse

# JavaScript / fetch
fetch("http://localhost:8001/sse", {
  headers: { Authorization: "Bearer <your_key>" }
})
```

Leave `MCP_API_KEY` empty to disable authentication (local dev only).

---

## Claude Desktop / Claude Code Integration

### Via uv (stdio)

Add to `~/.config/claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "database": {
      "command": "uv",
      "args": ["run", "mcp", "run", "src/app/main.py"],
      "cwd": "/path/to/database-mcp-server"
    }
  }
}
```

The server reads credentials from `src/.env` automatically.

### Via Docker (stdio)

```json
{
  "mcpServers": {
    "database": {
      "command": "docker",
      "args": [
        "run", "-i", "--rm",
        "--env-file", "/path/to/database-mcp-server/.env",
        "database-mcp-server",
        "--transport", "stdio"
      ]
    }
  }
}
```

### Via Docker Compose SSE

Point your MCP client to the SSE endpoint exposed by `docker compose up -d`:

```
http://localhost:8001/sse
```

---

## Environment Variables

All variables are read from `.env` (repo root, `src/`, or `src/app/` — first found wins per key).
For docker-compose, the root `.env` is the single source of truth — `MYSQL_HOST` and `MYSQL_PORT` are automatically overridden to the internal Docker network values.

### MySQL Connection

| Variable | Default | Required | Description |
|---|---|---|---|
| `MYSQL_ROOT_PASSWORD` | — | **Yes** | MySQL root password (docker-compose only) |
| `MYSQL_HOST` | `127.0.0.1` | No | MySQL host (overridden to `db` inside docker-compose) |
| `MYSQL_PORT` | `8005` | No | MySQL port (overridden to `3306` inside docker-compose) |
| `MYSQL_USER` | `mcp_readonly` | No | MySQL username |
| `MYSQL_PASSWORD` | — | **Yes** | MySQL password |
| `MYSQL_DATABASE` | — | **Yes** | Database name |

### Ports

| Variable | Default | Description |
|---|---|---|
| `MYSQL_EXPOSED_PORT` | `8005` | Host port MySQL is exposed on by docker-compose |
| `MCP_PORT` | `8001` | Host port the MCP SSE server is exposed on by docker-compose |
| `MCP_INSPECTOR_PORT` | `8001` | Port for the MCP Inspector UI (`CLIENT_PORT` when running `mcp dev`) |

### Limits & Timeouts

| Variable | Default | Description |
|---|---|---|
| `MYSQL_QUERY_TIMEOUT_SECONDS` | `60` | Socket read/write timeout in seconds |
| `MCP_DEFAULT_ROW_LIMIT` | `100` | Default row cap when a tool omits `max_rows` |
| `MCP_MAX_SAMPLE_ROWS` | `50` | Max rows for `explore_table` |
| `MCP_MAX_QUERY_ROWS` | `500` | Hard ceiling for query tools (max `100000`) |
| `MCP_MAX_TABLES_LIST` | `200` | Max tables returned by `get_table_names` |
| `MCP_MAX_SCHEMA_ROWS` | `5000` | Max rows from `information_schema` |
| `MCP_MAX_COLUMNS_PER_TABLE` | `64` | Max columns per table in `explore_table` |

### Authentication & Rate Limiting

| Variable | Default | Description |
|---|---|---|
| `MCP_API_KEY` | _(empty)_ | Bearer token for HTTP transports. Clients send `Authorization: Bearer <value>`. Empty = disabled |
| `MCP_RATE_LIMIT_MAX_CALLS` | `60` | Max calls per tool per window (`0` = disabled) |
| `MCP_RATE_LIMIT_WINDOW_SECONDS` | `60` | Sliding window size in seconds |

### Writes, DDL & Caching

| Variable | Default | Description |
|---|---|---|
| `MCP_ENABLE_WRITES` | `false` | Master switch for DML tools (`insert_row`, `update_rows`, `delete_rows`). Must also be enabled in `enable_tools.yml` |
| `MCP_ENABLE_DDL` | `false` | Master switch for DDL tools (`create_table`, `add_column`, `drop_table`, …). Must also be enabled in `enable_tools.yml` |
| `MCP_MAX_AFFECTED_ROWS` | `1000` | Hard cap on rows a single `update_rows`/`delete_rows` may change; the statement is rolled back if exceeded |
| `MCP_SCHEMA_CACHE_TTL_SECONDS` | `30` | TTL for the schema-introspection cache (`0` disables caching). Invalidated automatically after any DDL |

### Table Exclusions

| Variable | Default | Description |
|---|---|---|
| `MYSQL_EXCLUDED_TABLES` | _(empty)_ | Comma-separated table names hidden from all tools (e.g. `sessions,api_keys`) |

### Tool Exposure (`enable_tools.yml`)

Which tools the server registers is controlled by `src/app/config/enable_tools.yml`, read once at start-up. A disabled tool is never registered, so clients cannot list or call it. Edit the file and restart the server to change what is exposed.

```yaml
# Fallback for any tool not mentioned below
default: true

# Explicit per-tool on/off switches
tools:
  get_table_names: true
  explore_table: true
  get_full_schema: true
  run_select_query: true
  run_raw_query: false      # hidden from clients

# Optional allow-list: if non-empty, ONLY these (plus tools:true) are exposed
enable: []

# Optional deny-list: always wins over everything else
disable: []
```

**Resolution order per tool** (first match wins): `disable` → `tools` value → `enable` → whitelist mode (`enable` non-empty ⇒ off) → `default`. If the file is missing or empty, every tool is enabled. On start-up the server logs which tools were registered and which were disabled.

---

## Security

- **Bearer token authentication** — HTTP transports (SSE, streamable-HTTP) require `Authorization: Bearer <MCP_API_KEY>` on every request, validated with constant-time comparison before any tool runs. stdio transport has no HTTP layer; access is controlled by process ownership.
- **Write operations blocked** — `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `TRUNCATE`, `GRANT`, `REVOKE`, `SET`, `CALL`, `LOAD`, `LOCK`, and more are rejected at the application layer.
- **Comment stripping** — `/* */`, `--`, and `#` comments are removed before validation to prevent bypass attempts.
- **Single-statement enforcement** — semicolons inside queries are rejected.
- **Table identifier validation** — prevents SQL identifier injection in `explore_table`.
- **Sensitive table exclusion** — use `MYSQL_EXCLUDED_TABLES` to hide `sessions`, `api_keys`, `payment_details`, etc.
- **Row caps** — all tools respect configurable limits to protect your database server.
- **Rate limiting** — sliding window per tool prevents abuse.
- **Non-root Docker user** — container runs as `uid/gid 10001`.
- **Recommended** — use a MySQL user with `GRANT SELECT` only for defense in depth.

---

## Sample Database

A ready-to-use 18-table tech/SaaS schema is included. It is loaded automatically by docker-compose on first startup.

To import manually:

```bash
mysql -u root -p your_database < database/table.sql
mysql -u root -p your_database < database/data.sql
```

Tables: `users`, `user_profiles`, `roles`, `permissions`, `user_roles`, `role_permissions`, `categories`, `tags`, `posts`, `post_tags`, `comments`, `likes`, `followers`, `notifications`, `audit_logs`, `password_reset_tokens`, `oauth_accounts`, `api_keys`.

---

## Testing

Unit tests (guards, schema cache, config resolution) need no database. The
end-to-end test in `tests/test_integration.py` exercises every tool against a
real MySQL and **skips** automatically if one is not reachable.

```bash
# Unit tests only (no database needed)
uv run pytest tests/test_guards.py

# Spin up a throwaway MySQL for the integration test, then run everything
docker run -d --name mcp-test-db \
  -e MYSQL_ROOT_PASSWORD=testroot -e MYSQL_DATABASE=testdb \
  -e MYSQL_USER=mcp -e MYSQL_PASSWORD=mcppass -p 13306:3306 \
  -v "$PWD/database/table.sql:/docker-entrypoint-initdb.d/01_schema.sql:ro" \
  -v "$PWD/database/data.sql:/docker-entrypoint-initdb.d/02_data.sql:ro" \
  mysql:8.4

uv run pytest                       # all tests
docker rm -f mcp-test-db            # tear the test DB down when done
```

The integration test connects to `127.0.0.1:13306` (`mcp`/`testdb`) by default;
override with `MCP_TEST_HOST`, `MCP_TEST_PORT`, `MCP_TEST_USER`,
`MCP_TEST_PASSWORD`, `MCP_TEST_DB`.

---

## Project Structure

```
database-mcp-server/
├── src/
│   └── app/
│       ├── main.py                  # FastMCP server entry point + lifespan
│       ├── config/
│       │   ├── settings.py          # Pydantic-settings (loads .env)
│       │   ├── tool_config.py       # Loads enable_tools.yml, resolves on/off
│       │   └── enable_tools.yml     # Which tools are exposed at start-up
│       ├── core/
│       │   ├── auth.py              # API key verification
│       │   └── mysql_client.py      # Query validator + executor
│       ├── tools/
│       │   ├── __init__.py          # MCP tool registration (thin wrappers over the ops classes)
│       │   ├── sql_base.py          # SqlOperations base class: shared guardrails + DB helpers
│       │   ├── query_ops.py         # QueryOperations: listing / exploration / SELECT
│       │   ├── schema_ops.py        # SchemaOperations: cached introspection + cache mgmt
│       │   ├── row_ops.py           # RowOperations: insert / update / delete (DML)
│       │   ├── column_ops.py        # ColumnOperations: add / drop / rename / modify column (DDL)
│       │   ├── table_ops.py         # TableOperations: create / rename / truncate / drop table (DDL)
│       │   ├── connection.py        # Async pool (asyncmy) + write/transaction helpers
│       │   ├── rate_limit.py        # Sliding-window rate limiter
│       │   ├── readonly_sql.py      # Token blocklist + prefix allowlist
│       │   ├── schema_cache.py      # TTL cache for schema introspection
│       │   └── excluded_tables.py   # Table exclusion checks
│       └── prompts/                 # MCP prompt templates
├── database/
│   ├── table.sql                    # Schema (18 tables)
│   └── data.sql                     # Sample seed data
├── tests/                           # Unit (test_guards) + integration (test_integration)
├── .github/workflows/dev-ci.yml     # CI: build image + run tests on push to dev
├── .env.example                     # Environment variable template
├── .env                             # Your local config (gitignored)
├── src/.env                         # Local dev config for `cd src && mcp run` (gitignored)
├── Dockerfile                       # Two-stage build; non-root runtime user
├── docker-compose.yml               # MySQL + MCP server services
├── pyproject.toml                   # Dependencies managed by uv
└── LICENSE                          # MIT
```

---

## Contributing

Pull requests are welcome. For major changes open an issue first.

1. Fork the repo
2. Create a branch: `git checkout -b feature/my-feature`
3. Commit your changes
4. Push and open a PR

---

## License

MIT — see [LICENSE](LICENSE). Free to use in personal and commercial projects.
