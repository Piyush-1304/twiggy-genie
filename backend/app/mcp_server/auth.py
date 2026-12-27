from contextvars import ContextVar, Token
from typing import Any

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.exceptions import AuthenticationError, NotFoundError
from app.core.security import decode_access_token, extract_bearer_token
from app.database.session import SessionLocal
from app.services.auth_service import get_user_with_profile

# Holds the authenticated user ID for the duration of an MCP HTTP request
_authenticated_user_id: ContextVar[str | None] = ContextVar("mcp_authenticated_user_id", default=None)


def get_current_mcp_user_id() -> str:
    user_id = _authenticated_user_id.get()
    if not user_id:
        raise AuthenticationError("Unauthenticated MCP request. Provide a valid Bearer token.")
    return user_id


def set_current_mcp_user_id(user_id: str) -> Token[str | None]:
    return _authenticated_user_id.set(user_id)


def reset_current_mcp_user_id(token: Token[str | None]) -> None:
    _authenticated_user_id.reset(token)


class MCPBearerAuthMiddleware:
    """ASGI middleware enforcing Bearer JWT auth on all /mcp Streamable HTTP requests.

    Sets the verified user_id in a ContextVar so MCP tools NEVER trust a user_id
    supplied by an AI model or client payload.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Allow CORS preflight requests through cleanly
        if scope.get("method", "").upper() == "OPTIONS":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        raw_auth = headers.get(b"authorization")
        auth_header = raw_auth.decode("latin-1") if raw_auth else None

        try:
            token_str = extract_bearer_token(auth_header)
            claims = decode_access_token(token_str)
            user_id = str(claims["sub"])
            with SessionLocal() as db:
                get_user_with_profile(db, user_id)
        except (AuthenticationError, NotFoundError) as exc:
            response = JSONResponse(
                status_code=401,
                content={
                    "error": {
                        "code": "AUTHENTICATION_FAILED",
                        "message": str(exc.message if hasattr(exc, "message") else exc),
                    }
                },
                headers={"WWW-Authenticate": 'Bearer realm="twiggy-genie-mcp"'},
            )
            await response(scope, receive, send)
            return

        ctx_token = set_current_mcp_user_id(user_id)
        # Also attach to ASGI state for observability/debugging
        scope.setdefault("state", {})["mcp_user_id"] = user_id
        try:
            await self.app(scope, receive, send)
        finally:
            reset_current_mcp_user_id(ctx_token)
