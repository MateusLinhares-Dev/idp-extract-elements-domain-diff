from typing import Protocol

from src.idp_parser_edge.shared.domain.document import DocumentFile


class DocumentSource(Protocol):
    async def download(self, workflow_id: str, document_id: str) -> DocumentFile:
        ...
