from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from src.idp_parser_edge.modules.consumers.application.dto import ConsumerDTO
from src.idp_parser_edge.modules.consumers.application.use_cases import ConsumerService
from src.idp_parser_edge.modules.consumers.dep import get_consumer_service
from src.idp_parser_edge.modules.consumers.domain.consumer import Permission
from src.idp_parser_edge.shared.config import Settings, get_settings

router = APIRouter(prefix="/auth", tags=["Auth"])
_bearer = HTTPBearer(auto_error=False)
_ALGORITHM = "HS256"


class TokenRequest(BaseModel):
    client_id: str
    client_secret: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail=detail, headers={"WWW-Authenticate": "Bearer"})


@router.post("/token")
async def issue_token(
    body: TokenRequest,
    service: Annotated[ConsumerService, Depends(get_consumer_service)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenResponse:
    consumer = await service.authenticate(body.client_id, body.client_secret)

    ttl = timedelta(minutes=settings.auth_token_ttl_minutes)
    now = datetime.now(UTC)
    token = jwt.encode(
        {"sub": consumer.consumer_id, "iat": now, "exp": now + ttl},
        settings.auth_secret.get_secret_value(),
        algorithm=_ALGORITHM,
    )
    return TokenResponse(access_token=token, expires_in=int(ttl.total_seconds()))


def require_permission(permission: Permission):
    async def dependency(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
        settings: Annotated[Settings, Depends(get_settings)],
        service: Annotated[ConsumerService, Depends(get_consumer_service)],
    ) -> ConsumerDTO:
        if credentials is None:
            raise _unauthorized("Envie Authorization: Bearer <token> (obtenha em POST /auth/token)")
        try:
            claims = jwt.decode(
                credentials.credentials,
                settings.auth_secret.get_secret_value(),
                algorithms=[_ALGORITHM],
                options={"require": ["exp", "sub"]},
            )
        except jwt.ExpiredSignatureError:
            raise _unauthorized("Token expirado") from None
        except jwt.InvalidTokenError:
            raise _unauthorized("Token inválido") from None
        return await service.authorize(claims["sub"], permission)

    return dependency
