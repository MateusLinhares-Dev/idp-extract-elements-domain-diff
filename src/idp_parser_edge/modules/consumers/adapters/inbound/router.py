from datetime import datetime
from typing import Annotated, Self

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field

from src.idp_parser_edge.modules.consumers.adapters.inbound.auth import require_permission
from src.idp_parser_edge.modules.consumers.application.dto import ConsumerCredentialsDTO, ConsumerDTO
from src.idp_parser_edge.modules.consumers.application.use_cases import ConsumerService
from src.idp_parser_edge.modules.consumers.dep import get_consumer_service
from src.idp_parser_edge.modules.consumers.domain.consumer import ConsumerStatus, Permission

router = APIRouter(
    prefix="/consumers",
    tags=["Consumers"],
    dependencies=[Depends(require_permission(Permission.ADMIN))],
)
Service = Annotated[ConsumerService, Depends(get_consumer_service)]


class CreateConsumerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, description="Quem vai usar a API, ex.: 'SE Suite - teste'")
    permissions: list[Permission] = Field(default=[Permission.IDP_PROCESS, Permission.IDP_READ])


class UpdateConsumerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    permissions: list[Permission] | None = None
    status: ConsumerStatus | None = Field(None, description="inactive bloqueia o consumer na hora")


class ConsumerResponse(BaseModel):
    consumer_id: str = Field(..., description="Use como client_id em POST /auth/token")
    name: str
    permissions: list[str]
    status: str
    created_at: datetime

    @classmethod
    def from_output(cls, data: ConsumerDTO) -> Self:
        return cls(
            consumer_id=data.consumer_id,
            name=data.name,
            permissions=data.permissions,
            status=data.status,
            created_at=data.created_at,
        )


class ConsumerCreatedResponse(ConsumerResponse):
    client_secret: str = Field(..., description="Aparece só nesta resposta. Guarde: não dá para consultar depois.")

    @classmethod
    def from_credentials(cls, data: ConsumerCredentialsDTO) -> Self:
        return cls(**ConsumerResponse.from_output(data.consumer).model_dump(), client_secret=data.client_secret)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_consumer(body: CreateConsumerRequest, service: Service) -> ConsumerCreatedResponse:
    credentials = await service.register(name=body.name, permissions=body.permissions)
    return ConsumerCreatedResponse.from_credentials(credentials)


@router.get("")
async def list_consumers(service: Service) -> list[ConsumerResponse]:
    return [ConsumerResponse.from_output(c) for c in await service.list_all()]


@router.get("/{consumer_id}")
async def get_consumer(consumer_id: str, service: Service) -> ConsumerResponse:
    return ConsumerResponse.from_output(await service.get(consumer_id))


@router.patch("/{consumer_id}")
async def update_consumer(consumer_id: str, body: UpdateConsumerRequest, service: Service) -> ConsumerResponse:
    updated = await service.update(
        consumer_id, name=body.name, permissions=body.permissions, status=body.status
    )
    return ConsumerResponse.from_output(updated)
