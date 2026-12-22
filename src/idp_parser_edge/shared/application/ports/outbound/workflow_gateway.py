from typing import Protocol

from src.idp_parser_edge.shared.domain.document import DocumentType


class WorkflowGateway(Protocol):
    async def route_classification(self, workflow_id: str, document_type: DocumentType) -> None:
        ...

    async def report_failure(self, workflow_id: str, message: str, *, route_to_exception: bool) -> None:
        ...
