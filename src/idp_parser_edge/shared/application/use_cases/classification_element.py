from src.idp_parser_edge.shared.application.dto import (
    CreateClassificationDocumentDTO,
    RequestDTOClassification,
)
from src.idp_parser_edge.shared.domain.classification import Classification


class ClassificationElementUseCase:

    async def classification(self, data: CreateClassificationDocumentDTO) -> RequestDTOClassification:
        classification = Classification.create(
            workflow_id=data.workflow_id,
            document_id=data.document_id,
            idempotency_key=data.idempotency_key,
        )
        return RequestDTOClassification.from_entity(classification)
