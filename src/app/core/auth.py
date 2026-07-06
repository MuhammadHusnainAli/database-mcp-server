"""
Bearer token authentication middleware for the MCP server.

Applied to SSE and streamable-HTTP transports. Validates the
Authorization: Bearer <token> header against MCP_API_KEY from .env.

stdio transport has no HTTP headers — auth is skipped there automatically
(the server only runs if the caller controls the process environment).

When MCP_API_KEY is empty, all requests are allowed (dev mode).
"""

import hmac

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.config.settings import get_settings


class BearerAuthMiddleware(BaseHTTPMiddleware):
    """Reject requests whose Authorization header does not match MCP_API_KEY."""

    async def dispatch(self, request: Request, call_next) -> Response:
        expected = get_settings().mcp_api_key
        if not expected:
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.lower().startswith("bearer "):
            return JSONResponse(
                {
                    "error": "Unauthorized",
                    "detail": "Authorization: Bearer <token> header is required",
                },
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = auth_header[7:]  # strip "Bearer "
        if not hmac.compare_digest(token.encode(), expected.encode()):
            return JSONResponse(
                {"error": "Unauthorized", "detail": "Invalid bearer token"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )

        return await call_next(request)
