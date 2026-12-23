import asyncio

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from starlette.requests import Request
from starlette.responses import JSONResponse
from plurality_mcp_server.auth import JWTAuthMiddleware, prewarm_jwks
from plurality_mcp_server.instructions import SERVER_INSTRUCTIONS
from plurality_mcp_server.tools import REMOVED_TOOLS, register_tools


class MemoryMCP(FastMCP):
    """FastMCP that explains what to use when a removed tool is called."""

    async def call_tool(self, name, arguments):
        if name in REMOVED_TOOLS:
            raise ToolError(REMOVED_TOOLS[name])
        return await super().call_tool(name, arguments)


# ── MCP app ──
# host="0.0.0.0" for container networking. Authentication is enforced by the
# JWT/PAT auth middleware wrapped around the ASGI app below.
# `name` is what clients see in serverInfo; it does not affect the /mcp path.
mcp_app = MemoryMCP(
    name="AI Context Flow",
    instructions=SERVER_INSTRUCTIONS,
    stateless_http=True,
    json_response=True,
    host="0.0.0.0",
    port=5051,
)
register_tools(mcp_app)


# Liveness probe. Unauthenticated (the auth middleware exempts /health) and
# touches nothing downstream, so it answers even when the backend or Hydra is
# down: it reports that this process is up, not that the whole stack is.
@mcp_app.custom_route("/health", methods=["GET"])
async def health(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "plurality-mcp-server"})


# ── ASGI app (Starlette under the hood) ──
mcp_server = mcp_app.streamable_http_app()

# ── Middleware (pure ASGI — no BaseHTTPMiddleware) ──
# JWT auth middleware validates Hydra tokens locally via JWKS
mcp_server = JWTAuthMiddleware(mcp_server)
# CORS — handled entirely by Traefik (see ory-hydra/dynamic.yml).
# DO NOT enable app-level CORSMiddleware — duplicate headers cause browser rejections.


# ── Startup: pre-warm JWKS cache ──
_original_app = mcp_server

async def _app_with_jwks_prewarm(scope, receive, send):
    """Wrapper that pre-warms JWKS on the first ASGI lifespan startup."""
    if scope["type"] == "lifespan":
        async def _receive_wrapper():
            message = await receive()
            if message.get("type") == "lifespan.startup":
                asyncio.ensure_future(prewarm_jwks())
            return message
        await _original_app(scope, _receive_wrapper, send)
    elif scope["type"] == "http":
        # Log every incoming HTTP request at the outermost layer
        path = scope.get("path", "?")
        method = scope.get("method", "?")
        headers = {k.decode(): v.decode() for k, v in scope.get("headers", [])}
        # Never log any part of the Authorization header (PATs/JWTs).
        has_auth = "authorization" in headers
        # The User-Agent shows which apps client_app.py does not recognise yet.
        agent = "".join(c for c in headers.get("user-agent", "") if c.isprintable())[:80]
        print(f"[REQ] {method} {path} | auth={'present' if has_auth else 'none'} | agent={agent or 'none'}", flush=True)

        # Capture the response status
        async def _send_wrapper(message):
            if message.get("type") == "http.response.start":
                status = message.get("status", "?")
                print(f"[RES] {method} {path} | status={status}", flush=True)
            await send(message)

        await _original_app(scope, receive, _send_wrapper)
    else:
        await _original_app(scope, receive, send)

mcp_server = _app_with_jwks_prewarm
