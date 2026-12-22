from typing import Protocol

from src.idp_parser_edge.shared.application.dto import (
    CreateClassificationDocumentDTO,
    RequestDTOClassification,
)


class MergeDocumentAndClassification(Protocol):
    async def classification(self, data: CreateClassificationDocumentDTO) -> RequestDTOClassification:
        ...


class GetClassificationJob(Protocol):
    async def get_job(self, job_id: str, consumer_id: str) -> RequestDTOClassification:
        ...


class ProcessClassificationJob(Protocol):
    async def process(self, job_id: str) -> None:
        ...
