from src.idp_parser_edge.shared.application.dto import (
    CreateClassificationDocumentDTO,
    RequestDTOClassification,
)
from src.idp_parser_edge.shared.application.ports.inbound.execute import MergeDocumentAndClassification


async def execute_process(
    document_processor: MergeDocumentAndClassification,
    ticket_data: CreateClassificationDocumentDTO,
) -> RequestDTOClassification:
    return await document_processor.classification(data=ticket_data)
