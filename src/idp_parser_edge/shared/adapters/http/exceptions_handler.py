from fastapi import status, Request, FastAPI
from fastapi.responses import JSONResponse
from collections.abc import Awaitable, Callable

from src.idp_parser_edge.shared.domain.exceptions import (DomainError, DomainValidatorError, BusinessRuleViolationError, ValueObjectValidationError, InvalidClassificationDescriptionError)
from src.idp_parser_edge.shared.application.exceptions import ApplicationError, InvalidInputError, NotFoundError, ForbiddenError, IdempotencyConflictError, InvalidCredentialsError


type ExceptionHandler = Callable[[Request, Exception], Awaitable[JSONResponse]]

STATUS_CODE_BY_ERROR: dict[type[Exception], int] = {
    DomainValidatorError: status.HTTP_400_BAD_REQUEST,
    BusinessRuleViolationError: status.HTTP_409_CONFLICT,
    DomainError: status.HTTP_400_BAD_REQUEST,
    ForbiddenError: status.HTTP_403_FORBIDDEN,
    InvalidCredentialsError: status.HTTP_401_UNAUTHORIZED,
    InvalidInputError: status.HTTP_400_BAD_REQUEST,
    NotFoundError: status.HTTP_404_NOT_FOUND,
    IdempotencyConflictError: status.HTTP_409_CONFLICT,
    ApplicationError: status.HTTP_500_INTERNAL_SERVER_ERROR,
    ValueObjectValidationError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    InvalidClassificationDescriptionError: status.HTTP_422_UNPROCESSABLE_CONTENT
}

def _build_handler(status_code: int) -> ExceptionHandler:
    async def handler(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=status_code,
            content={"detail": str(exc)},
        )
    return handler

def register_exception_handlers(app: FastAPI) -> None:
    for error_type, status_code in STATUS_CODE_BY_ERROR.items():
        app.add_exception_handler(error_type, _build_handler(status_code))
