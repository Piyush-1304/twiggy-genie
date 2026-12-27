import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.routing import Route

from app.api import auth, cart, genie, health, orders, restaurants
from app.core.config import get_settings
from app.core.exceptions import TwiggyError
from app.core.logging import configure_logging
from app.database.seed import seed_database
from app.database.session import Base, SessionLocal, engine
from app.mcp_server.server import create_mcp_asgi_app

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(debug=settings.debug)

    mcp_asgi_app, mcp_session_manager = create_mcp_asgi_app()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # Ensure schema exists for local SQLite dev; idempotently seed official dataset
        Base.metadata.create_all(bind=engine)
        try:
            with SessionLocal() as db:
                seed_database(db)
        except Exception:
            logger.exception("Dataset auto-seeding encountered an error during startup.")

        async with mcp_session_manager.run():
            logger.info("Twiggy Genie API + Streamable HTTP MCP server started at /mcp")
            yield

    app = FastAPI(
        title="Twiggy Genie API",
        version="1.0.0",
        description=(
            "Food delivery commerce backend, Streamable HTTP MCP server (/mcp), "
            "and Gemini-powered conversational Genie agent."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Mcp-Session-Id"],
    )

    @app.exception_handler(TwiggyError)
    async def twiggy_error_handler(_request: Request, exc: TwiggyError):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    @app.get("/")
    def root():
        return {
            "service": "Twiggy Genie",
            "docs": "/docs",
            "health": "/health",
            "mcp_endpoint": "/mcp",
            "eval_token_endpoint": "/api/eval/token",
        }

    # REST API routers
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(restaurants.router)
    app.include_router(cart.router)
    app.include_router(orders.router)
    app.include_router(genie.router)

    # Mount Streamable HTTP MCP endpoint at BOTH /mcp and /mcp/ without 307 redirects
    class _MCPStarletteEndpoint:
        def __init__(self, asgi_app):
            self.asgi_app = asgi_app

        async def __call__(self, scope, receive, send):
            await self.asgi_app(scope, receive, send)

    mcp_handler = _MCPStarletteEndpoint(mcp_asgi_app)
    app.router.routes.append(
        Route("/mcp", endpoint=mcp_handler, methods=["GET", "POST", "DELETE", "OPTIONS"], include_in_schema=False)
    )
    app.router.routes.append(
        Route("/mcp/", endpoint=mcp_handler, methods=["GET", "POST", "DELETE", "OPTIONS"], include_in_schema=False)
    )

    return app


app = create_app()
