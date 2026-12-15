from typing import Protocol

from src.idp_parser_edge.shared.application.dto import (
    CreateClassificationDocumentDTO,
    RequestDTOClassification,
)


class MergeDocumentAndClassification(Protocol):
    async def classification(self, data: CreateClassificationDocumentDTO) -> RequestDTOClassification:
        ...
