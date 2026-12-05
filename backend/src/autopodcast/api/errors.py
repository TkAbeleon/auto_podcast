"""Gestion cohérente des erreurs HTTP au format {"error": {code, message}}."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from autopodcast.application.errors import (
    ApplicationError,
    ConflictError,
    NotFoundError,
    PayloadTooLargeError,
)

logger = logging.getLogger(__name__)

_STATUS_CODES = {
    404: ("not_found", "La route demandée n'existe pas."),
    405: ("method_not_allowed", "Cette méthode HTTP n'est pas autorisée pour cette route."),
}


def error_response(
    status_code: int,
    code: str,
    message: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
        headers=headers,
    )


async def _http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    code, message = _STATUS_CODES.get(
        exc.status_code, ("http_error", "La requête n'a pas pu être traitée.")
    )
    headers = {"Allow": exc.headers["Allow"]} if exc.headers and "Allow" in exc.headers else None
    return error_response(exc.status_code, code, message, headers)


async def _validation_handler(_: Request, __: RequestValidationError) -> JSONResponse:
    return error_response(422, "validation_error", "Les données de la requête sont invalides.")


async def _application_handler(_: Request, exc: ApplicationError) -> JSONResponse:
    return error_response(400, exc.code, exc.message)


async def _not_found_handler(_: Request, exc: NotFoundError) -> JSONResponse:
    return error_response(404, exc.code, exc.message)


async def _conflict_handler(_: Request, exc: ConflictError) -> JSONResponse:
    return error_response(409, exc.code, exc.message)


async def _too_large_handler(_: Request, exc: PayloadTooLargeError) -> JSONResponse:
    return error_response(413, exc.code, exc.message)


async def _unexpected_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "Erreur inattendue pendant le traitement de %s %s",
        request.method,
        request.url.path,
        exc_info=exc,
    )
    return error_response(500, "internal_server_error", "Une erreur interne est survenue.")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    app.add_exception_handler(RequestValidationError, _validation_handler)
    app.add_exception_handler(NotFoundError, _not_found_handler)
    app.add_exception_handler(ConflictError, _conflict_handler)
    app.add_exception_handler(PayloadTooLargeError, _too_large_handler)
    app.add_exception_handler(ApplicationError, _application_handler)
    app.add_exception_handler(Exception, _unexpected_handler)
