from dataclasses import dataclass
from datetime import date
from typing import Self

from src.idp_parser_edge.shared.domain.classification import Classification


@dataclass(frozen=True, slots=True, kw_only=True)
class CreateClassificationDocumentDTO:
    consumer_id: str
    workflow_id: str
    document_id: str
    idempotency_key: str


@dataclass(frozen=True, slots=True, kw_only=True)
class RequestDTOClassification:
    job_id: str
    workflow_id: str
    document_id: str
    idempotency_key: str
    started_at: date
    document_classification: str
    job_status: str
    document_type: str | None
    failure_reason: str

    @classmethod
    def from_entity(cls, classification: Classification) -> Self:
        document_type = classification.document_type
        return cls(
            job_id=str(classification.job_id),
            workflow_id=classification.workflow_id,
            document_id=classification.document_id,
            idempotency_key=classification.idempotency_key,
            started_at=classification.started_at,
            document_classification=classification.status.value,
            job_status=classification.job_status.value,
            document_type=document_type.value if document_type is not None else None,
            failure_reason=classification.failure_reason,
        )
