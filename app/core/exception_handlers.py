import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.types import ASGIApp, Message, Receive, Scope, Send


logger = logging.getLogger(__name__)

# Only application-controlled messages and field names may reach the response.
VALIDATION_MESSAGES = {
    "missing": "Field required",
    "string_type": "Input must be a string",
    "string_too_short": "String is too short",
    "string_too_long": "String is too long",
    "string_pattern_mismatch": "Input does not match the required format",
    "enum": "Input is not an allowed value",
    "extra_forbidden": "Extra inputs are not permitted",
    "value_error": "Input failed validation",
    "int_parsing": "Input must be a valid integer",
    "int_type": "Input must be an integer",
    "greater_than_equal": "Input is below the minimum value",
    "model_attributes_type": "Input must be an object",
    "model_type": "Input must be an object",
    "json_invalid": "Invalid JSON",
}
PUBLIC_LOCATIONS = frozenset({
    "body", "path", "query", "header", "cookie",
    "id", "user_id", "email", "name", "age", "phone_number", "password",
    "gender", "department", "role", "is_active", "created_at", "updated_at",
    "hashed_password", "keyword",
})


async def handle_request_validation_error(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    details = []
    for error in exc.errors():
        error_type = error.get("type")
        if not isinstance(error_type, str) or error_type not in VALIDATION_MESSAGES:
            error_type = "validation_error"

        location = [
            part if type(part) is int or (
                isinstance(part, str) and part in PUBLIC_LOCATIONS
            ) else "<redacted>"
            for part in error.get("loc", ())
        ]
        if error_type == "extra_forbidden" and len(location) > 1:
            location[-1] = "<redacted>"

        details.append({
            "type": error_type,
            "loc": location,
            "msg": VALIDATION_MESSAGES.get(error_type, "Invalid input"),
        })
    return JSONResponse(status_code=422, content={"detail": details})


class InternalServerErrorMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def track_response_start(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, track_response_start)
        except Exception as exc:
            category = "database" if isinstance(exc, SQLAlchemyError) else "application"
            logger.error(
                "Unhandled HTTP error (category=%s, response_started=%s)",
                category,
                response_started,
            )
            if response_started:
                # Abort the response without passing the original error to server logs.
                raise RuntimeError("HTTP response failed after it started") from None

            response = JSONResponse(
                status_code=500,
                content={"detail": "서버 내부 오류가 발생했습니다."},
            )
            await response(scope, receive, send)
