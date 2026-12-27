from typing import Any


class TwiggyError(Exception):
    """Base domain exception with machine-readable code and HTTP status."""

    status_code: int = 400
    code: str = "TWIGGY_ERROR"

    def __init__(self, message: str, *, code: str | None = None, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        self.details = details or {}


class AuthenticationError(TwiggyError):
    status_code = 401
    code = "AUTHENTICATION_FAILED"


class AuthorizationError(TwiggyError):
    status_code = 403
    code = "FORBIDDEN"


class NotFoundError(TwiggyError):
    status_code = 404
    code = "NOT_FOUND"


class ConflictError(TwiggyError):
    status_code = 409
    code = "CONFLICT"


class SafetyViolationError(TwiggyError):
    status_code = 422
    code = "SAFETY_VIOLATION"


class ValidationError(TwiggyError):
    status_code = 422
    code = "VALIDATION_ERROR"


class RestaurantClosedError(TwiggyError):
    status_code = 409
    code = "RESTAURANT_CLOSED"


class ConfirmationError(TwiggyError):
    status_code = 409
    code = "CONFIRMATION_INVALID"
