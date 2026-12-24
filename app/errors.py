"""Turns every kind of failure into the same JSON shape.

    {"error": {"code": "not_found", "message": "...", "fields": []}}

v1 replies also keep the "detail" they always had, so existing users don't break.
"""

import logging
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

from app.predictions.service import NoGamesError

logger = logging.getLogger("uvicorn.error")

CODES = {
    400: "bad_request",
    404: "not_found",
    405: "method_not_allowed",
    422: "invalid_parameter",
    503: "service_unavailable",
}


class InvalidParameterError(Exception):
    """A parameter is fine by itself but wrong together with another one."""

    def __init__(self, name: str, message: str) -> None:
        super().__init__(message)
        self.name = name
        self.message = message


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(InvalidParameterError, _invalid_combination)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(NoGamesError, _no_games)
    app.add_exception_handler(OperationalError, _database_problem)
    app.add_exception_handler(Exception, _unexpected)


def _reply(
    request: Request,
    status: int,
    message: str,
    *,
    fields: Sequence[dict[str, str]] = (),
    detail: Any = None,
    code: str | None = None,
    headers: Any = None,
) -> JSONResponse:
    content: dict[str, Any] = {
        "error": {
            "code": code or CODES.get(status, "error"),
            "message": message,
            "fields": list(fields),
        }
    }
    if not request.url.path.startswith("/v2"):
        content = {"detail": detail if detail is not None else message} | content
    return JSONResponse(status_code=status, content=content, headers=headers)


async def _invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    # The submitted value is left out on purpose. Values such as NaN cannot be
    # written as JSON, so repeating them would crash the reply.
    problems = [
        {"type": item["type"], "loc": item["loc"], "msg": item["msg"]}
        for item in error.errors()
    ]
    fields = [
        {
            # loc is like ("query", "limit"); the first part only says where it was.
            "name": ".".join(str(part) for part in item["loc"][1:]) or str(item["loc"][0]),
            "message": "Unknown parameter"
            if item["type"] == "extra_forbidden"
            else item["msg"].removeprefix("Value error, "),
        }
        for item in problems
    ]
    return _reply(
        request, 422, "Some values in the request are not valid", fields=fields, detail=problems
    )


async def _invalid_combination(request: Request, error: InvalidParameterError) -> JSONResponse:
    fields = [{"name": error.name, "message": error.message}]
    return _reply(request, 422, error.message, fields=fields)


async def _http_error(request: Request, error: HTTPException) -> JSONResponse:
    return _reply(request, error.status_code, str(error.detail), headers=error.headers)


async def _no_games(request: Request, error: NoGamesError) -> JSONResponse:
    return _reply(request, 503, "No finished games are loaded yet")


async def _database_problem(request: Request, error: OperationalError) -> JSONResponse:
    # Log the details for us, but don't send them to the caller.
    logger.error("Database problem: %s", error.orig)
    return _reply(request, 503, "The database is not available. Is it running and set up?")


async def _unexpected(request: Request, error: Exception) -> JSONResponse:
    # The server still logs the full error.
    return _reply(request, 500, "Something went wrong on the server", code="internal_error")
