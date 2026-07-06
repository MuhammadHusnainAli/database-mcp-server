# Database MCP Server

A free, open-source, **read-only MySQL MCP server** that lets AI assistants (Claude, etc.) safely explore and query your MySQL database — without ever executing a write operation.

> **License:** MIT — free to use, modify, and distribute.

---

## What It Does

Connects your MySQL database to any MCP-compatible AI client and exposes five safe, read-only tools:

| Tool | Description |
|---|---|
| `get_table_names` | Lists all tables in the configured database |
| `explore_table` | Returns column definitions + sample rows for any table |
| `get_full_schema` | Full schema dump — all tables, columns, types, and keys |
| `run_select_query` | Runs `SELECT` / `WITH … SELECT` statements only |
| `run_raw_query` | Broader read-only support: `SELECT`, `SHOW`, `DESCRIBE`, `EXPLAIN` |

Every query is validated before execution. Write operations (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, etc.) are blocked at the application layer regardless of the MySQL user's privileges.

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

### Table Exclusions

| Variable | Default | Description |
|---|---|---|
| `MYSQL_EXCLUDED_TABLES` | _(empty)_ | Comma-separated table names hidden from all tools (e.g. `sessions,api_keys`) |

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

## Project Structure

```
database-mcp-server/
├── src/
│   └── app/
│       ├── main.py                  # FastMCP server entry point + lifespan
│       ├── config/
│       │   └── settings.py          # Pydantic-settings (loads .env)
│       ├── core/
│       │   ├── auth.py              # API key verification
│       │   └── mysql_client.py      # Query validator + executor
│       ├── tools/
│       │   ├── __init__.py          # Five MCP tool definitions
│       │   ├── connection.py        # Async pool (asyncmy)
│       │   ├── rate_limit.py        # Sliding-window rate limiter
│       │   ├── readonly_sql.py      # Token blocklist + prefix allowlist
│       │   └── excluded_tables.py   # Table exclusion checks
│       └── prompts/                 # MCP prompt templates
├── database/
│   ├── table.sql                    # Schema (18 tables)
│   └── data.sql                     # Sample seed data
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
