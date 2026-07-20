"""FastAPI host app for the token-obsession MCP server."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from token_obsession.core.config import get_settings
from token_obsession.mcp.server import mcp

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Start and stop the MCP session manager with the API app."""

    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)

if cors_allowed_origins := settings.cors_allowed_origins():
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_allowed_origins,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=[
            "Accept",
            "Content-Type",
            "Last-Event-Id",
            "MCP-Protocol-Version",
            "Mcp-Session-Id",
        ],
        expose_headers=["mcp-session-id"],
    )

app.mount(settings.mcp_mount_path, mcp.streamable_http_app())


@app.get("/health")
async def health() -> dict[str, str]:
    """Simple health endpoint."""

    return {"status": "ok", "chain": settings.default_chain, "mcp_path": settings.mcp_mount_path}


@app.get("/health/mcp-security")
async def mcp_security(request: Request) -> dict[str, object]:
    """Expose non-secret MCP security settings for deployment debugging."""

    return {
        "seen_host": request.headers.get("host"),
        "x_forwarded_host": request.headers.get("x-forwarded-host"),
        "forwarded": request.headers.get("forwarded"),
        "dns_rebinding_protection_enabled": (
            settings.mcp_dns_rebinding_protection_enabled
        ),
        "allowed_hosts": settings.resolved_mcp_allowed_hosts(),
        "allowed_origins": settings.mcp_allowed_origins(),
        "cors_allowed_origins": settings.cors_allowed_origins(),
    }
