from typing import Protocol

from src.idp_parser_edge.shared.domain.classification import Classification


class ClassificationJobRepository(Protocol):
    async def save_if_absent(self, job: Classification) -> tuple[Classification, bool]:
        ...

    async def get(self, job_id: str) -> Classification | None:
        ...

    async def save(self, job: Classification) -> None:
        ...
