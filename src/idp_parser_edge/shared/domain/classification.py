from dataclasses import dataclass, fields
from datetime import datetime, date
from zoneinfo import ZoneInfo
from uuid import uuid4
from typing import ClassVar, Self

from src.idp_parser_edge.shared.domain.status import ClassificationStatus, JobStatus
from src.idp_parser_edge.shared.domain.job import JobID
from src.idp_parser_edge.shared.domain.document import DocumentType
from src.idp_parser_edge.shared.domain.exceptions import (
    BusinessRuleViolationError,
    InvalidClassificationDescriptionError,
    ValueObjectValidationError,
)

def _utcnow() -> date:
    now = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    return now

@dataclass(eq=False, slots=True, kw_only=True)
class Classification:
    DESCRIPTION_MAX_LENGTH: ClassVar[int] = 5000
    FAILURE_REASON_MAX_LENGTH: ClassVar[int] = 1000

    job_id: JobID[str]
    consumer_id: str
    workflow_id: str
    document_id: str
    idempotency_key: str
    started_at: date
    status: ClassificationStatus = ClassificationStatus.UNCLASSIFIED
    job_status: JobStatus = JobStatus.PENDING
    description: str = ""
    document_type: DocumentType | None = None
    routed: bool = False
    failure_reason: str = ""

    def __post_init__(self) -> None:
        self.status = ClassificationStatus(self.status)
        self.job_status = JobStatus(self.job_status)
        if self.document_type is not None:
            self.document_type = DocumentType(self.document_type)
        field_invalid = [
            field.name
            for field in fields(self)
            if getattr(self, field.name) in (None, "")
            and field.name in ['consumer_id', 'workflow_id', 'idempotency_key', 'document_id']
        ]

        if field_invalid:
            raise ValueObjectValidationError(f"Os campos a seguir não podem ser vazios {', '.join(field_invalid)}")

    @classmethod
    def create(
        cls,
        *,
        consumer_id,
        workflow_id,
        document_id,
        idempotency_key
    ) -> Self:
        job_uuid = uuid4()
        job_id = JobID(value=job_uuid, workflow_id=workflow_id)
        now = _utcnow()

        return cls(
                job_id=job_id,
                consumer_id=consumer_id,
                workflow_id=workflow_id,
                document_id=document_id,
                idempotency_key=idempotency_key,
                started_at=now
        )

    def has_same_content(self, other: Classification) -> bool:
        return (self.workflow_id, self.document_id) == (other.workflow_id, other.document_id)

    def start_processing(self) -> None:
        self._require_job_status(JobStatus.PENDING, action="iniciar o processamento")
        self.job_status = JobStatus.PROCESSING

    def classify(self, document_type: DocumentType) -> None:
        self._require_job_status(JobStatus.PROCESSING, action="classificar")
        self.document_type = document_type
        self.status = ClassificationStatus.CLASSIFIED

    def mark_routed(self) -> None:
        self._require_job_status(JobStatus.PROCESSING, action="marcar como roteado")
        if self.document_type is None:
            raise BusinessRuleViolationError("O job precisa ser classificado antes de ser roteado no workflow")
        self.routed = True

    def complete(self) -> None:
        self._require_job_status(JobStatus.PROCESSING, action="concluir")
        if not self.routed:
            raise BusinessRuleViolationError("O job só pode ser concluído depois de roteado no workflow")
        self.job_status = JobStatus.COMPLETED

    def fail(self, reason: str) -> None:
        self._require_job_status(JobStatus.PROCESSING, action="registrar falha")
        self.failure_reason = reason.strip()[: self.FAILURE_REASON_MAX_LENGTH]
        self.job_status = JobStatus.FAILED

    def retry(self) -> None:
        self._require_job_status(JobStatus.FAILED, action="reprocessar")
        self.failure_reason = ""
        self.job_status = JobStatus.PENDING

    def _require_job_status(self, expected: JobStatus, *, action: str) -> None:
        if self.job_status is not expected:
            raise BusinessRuleViolationError(
                f"Não é possível {action}: o job {self.job_id} está "
                f"'{self.job_status.value}', esperado '{expected.value}'"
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
