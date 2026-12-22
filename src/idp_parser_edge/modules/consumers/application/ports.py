from typing import Protocol

from src.idp_parser_edge.modules.consumers.domain.consumer import Consumer


class ConsumerRepository(Protocol):
    async def save(self, consumer: Consumer) -> None: ...

    async def get(self, consumer_id: str) -> Consumer | None: ...

    async def list_all(self) -> list[Consumer]: ...
