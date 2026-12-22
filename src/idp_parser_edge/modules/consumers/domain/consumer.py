import hashlib
import hmac
import secrets
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Self

from src.idp_parser_edge.shared.domain.exceptions import ValueObjectValidationError

ADMIN_ID = "admin"


class Permission(StrEnum):
    IDP_PROCESS = "idp:process"
    IDP_READ = "idp:read"
    ADMIN = "consumers:admin"


class ConsumerStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


def hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


@dataclass(slots=True, kw_only=True)
class Consumer:
    consumer_id: str
    name: str
    secret_hash: str
    permissions: frozenset[Permission]
    status: ConsumerStatus = ConsumerStatus.ACTIVE
    created_at: datetime

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        if not self.name:
            raise ValueObjectValidationError("O nome do consumer não pode ser vazio")
        self.permissions = frozenset(Permission(p) for p in self.permissions)
        self.status = ConsumerStatus(self.status)

    @classmethod
    def register(cls, *, name: str, permissions: Iterable[Permission]) -> tuple[Self, str]:
        client_secret = secrets.token_urlsafe(32)
        consumer = cls(
            consumer_id=secrets.token_hex(8),
            name=name,
            secret_hash=hash_secret(client_secret),
            permissions=frozenset(permissions),
            created_at=datetime.now(UTC),
        )
        return consumer, client_secret

    @classmethod
    def admin(cls, admin_secret: str) -> Self:
        return cls(
            consumer_id=ADMIN_ID,
            name="Administrador",
            secret_hash=hash_secret(admin_secret),
            permissions=frozenset({Permission.ADMIN}),
            created_at=datetime.now(UTC),
        )

    def check_secret(self, client_secret: str) -> bool:
        return hmac.compare_digest(self.secret_hash, hash_secret(client_secret))

    def update(
        self,
        *,
        name: str | None = None,
        permissions: Iterable[Permission] | None = None,
        status: ConsumerStatus | None = None,
    ) -> None:
        if name is not None:
            if not name.strip():
                raise ValueObjectValidationError("O nome do consumer não pode ser vazio")
            self.name = name.strip()
        if permissions is not None:
            self.permissions = frozenset(Permission(p) for p in permissions)
        if status is not None:
            self.status = ConsumerStatus(status)

    @property
    def is_active(self) -> bool:
        return self.status is ConsumerStatus.ACTIVE

    def can(self, permission: Permission) -> bool:
        return self.is_active and permission in self.permissions
