from typing import Protocol

from src.idp_parser_edge.shared.domain.classification import Classification
from src.idp_parser_edge.shared.domain.document import DocumentFile


class DocumentStrategy[T](Protocol):
    async def extract(self, document: DocumentFile, job: Classification) -> T:
        ...

    async def submit(self, workflow_id: str, extraction: T) -> None:
        ...
