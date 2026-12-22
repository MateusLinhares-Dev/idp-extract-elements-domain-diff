from dataclasses import dataclass
from datetime import datetime
from typing import Self

from src.idp_parser_edge.modules.consumers.domain.consumer import Consumer


@dataclass(frozen=True, slots=True, kw_only=True)
class ConsumerDTO:
    consumer_id: str
    name: str
    permissions: list[str]
    status: str
    created_at: datetime

    @classmethod
    def from_entity(cls, consumer: Consumer) -> Self:
        return cls(
            consumer_id=consumer.consumer_id,
            name=consumer.name,
            permissions=sorted(p.value for p in consumer.permissions),
            status=consumer.status.value,
            created_at=consumer.created_at,
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class ConsumerCredentialsDTO:
    consumer: ConsumerDTO
    client_secret: str
