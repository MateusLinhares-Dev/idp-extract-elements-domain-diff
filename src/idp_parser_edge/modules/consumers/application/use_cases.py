from collections.abc import Iterable

from src.idp_parser_edge.modules.consumers.application.dto import ConsumerCredentialsDTO, ConsumerDTO
from src.idp_parser_edge.modules.consumers.application.ports import ConsumerRepository
from src.idp_parser_edge.modules.consumers.domain.consumer import ADMIN_ID, Consumer, ConsumerStatus, Permission
from src.idp_parser_edge.shared.application.exceptions import (
    ForbiddenError,
    InvalidCredentialsError,
    NotFoundError,
)


class ConsumerService:
    def __init__(self, repository: ConsumerRepository, *, admin_secret: str) -> None:
        self._repository = repository
        self._admin = Consumer.admin(admin_secret)

    async def register(self, *, name: str, permissions: Iterable[Permission]) -> ConsumerCredentialsDTO:
        consumer, client_secret = Consumer.register(name=name, permissions=permissions)
        await self._repository.save(consumer)
        return ConsumerCredentialsDTO(consumer=ConsumerDTO.from_entity(consumer), client_secret=client_secret)

    async def list_all(self) -> list[ConsumerDTO]:
        return [ConsumerDTO.from_entity(c) for c in await self._repository.list_all()]

    async def get(self, consumer_id: str) -> ConsumerDTO:
        return ConsumerDTO.from_entity(await self._require(consumer_id))

    async def update(
        self,
        consumer_id: str,
        *,
        name: str | None = None,
        permissions: Iterable[Permission] | None = None,
        status: ConsumerStatus | None = None,
    ) -> ConsumerDTO:
        consumer = await self._require(consumer_id)
        consumer.update(name=name, permissions=permissions, status=status)
        await self._repository.save(consumer)
        return ConsumerDTO.from_entity(consumer)

    async def authenticate(self, client_id: str, client_secret: str) -> ConsumerDTO:
        consumer = await self._find(client_id)
        if consumer is None or not consumer.is_active or not consumer.check_secret(client_secret):
            raise InvalidCredentialsError("client_id ou client_secret inválido")
        return ConsumerDTO.from_entity(consumer)

    async def authorize(self, consumer_id: str, permission: Permission) -> ConsumerDTO:
        consumer = await self._find(consumer_id)
        if consumer is None or not consumer.is_active:
            raise InvalidCredentialsError("Consumer inexistente ou desativado")
        if not consumer.can(permission):
            raise ForbiddenError(f"O consumer não tem a permissão '{permission.value}'")
        return ConsumerDTO.from_entity(consumer)

    async def _find(self, consumer_id: str) -> Consumer | None:
        if consumer_id == ADMIN_ID:
            return self._admin
        return await self._repository.get(consumer_id)

    async def _require(self, consumer_id: str) -> Consumer:
        consumer = await self._repository.get(consumer_id)
        if consumer is None:
            raise NotFoundError(f"Consumer '{consumer_id}' não encontrado")
        return consumer
