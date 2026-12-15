from dataclasses import dataclass, fields
from datetime import datetime, date
from zoneinfo import ZoneInfo
from uuid import uuid4
from typing import ClassVar, Self

from src.idp_parser_edge.shared.domain.status import ClassificationStatus
from src.idp_parser_edge.shared.domain.job import JobID
from src.idp_parser_edge.shared.domain.exceptions import ValueObjectValidationError, InvalidClassificationDescriptionError

def _utcnow() -> date:
    now = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    return now

@dataclass(eq=False, slots=True, kw_only=True)
class Classification:
    DESCRIPTION_MAX_LENGTH: ClassVar[int] = 5000

    job_id: JobID[str]
    workflow_id: str
    document_id: str
    idempotency_key: str
    started_at: date
    status: ClassificationStatus = ClassificationStatus.UNCLASSIFIED
    description: str = ""

    def __post_init__(self) -> None:
        self.status = ClassificationStatus(self.status)
        field_invalid = [
            field.name
            for field in fields(self)
            if getattr(self, field.name) in (None, "")
            and field.name in ['workflow_id', 'idempotency_key', 'document_id']
        ]

        if field_invalid:
            raise ValueObjectValidationError(f"Os campos a seguir não podem ser vazios {', '.join(field_invalid)}")

    @classmethod
    def create(
        cls,
        *,
        workflow_id,
        document_id,
        idempotency_key
    ) -> Self:
        job_uuid = uuid4()
        job_id = JobID(value=job_uuid, workflow_id=workflow_id)
        now = _utcnow()

        return cls(
                job_id=job_id,
                workflow_id=workflow_id,
                document_id=document_id,
                idempotency_key=idempotency_key,
                started_at=now
        )


    @classmethod
    def _normalize_description(cls, value: str) -> str:
        description = value.strip()

        if len(description) > cls.DESCRIPTION_MAX_LENGTH:
            raise InvalidClassificationDescriptionError(
                f"""A descrição deve ter no máximo
                {cls.DESCRIPTION_MAX_LENGTH} caracteres"""
            )

        return description
