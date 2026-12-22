from pydantic import BaseModel, Field, ConfigDict
from datetime import date

from src.idp_parser_edge.shared.application.dto import (
    CreateClassificationDocumentDTO,
    RequestDTOClassification,
)


class ClassificationDocumentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_id: str = Field(..., description="O workflow em que o documento foi instanciado")
    document_id: str = Field(..., description="O id do documento que será classificado")
    idempotency_key: str = Field(..., description="Chave de idempotência para evitar reprocessamento do mesmo documento")

    def to_input(self, consumer_id: str) -> CreateClassificationDocumentDTO:
        return CreateClassificationDocumentDTO(
            consumer_id=consumer_id,
            workflow_id=self.workflow_id,
            document_id=self.document_id,
            idempotency_key=self.idempotency_key,
        )


class ClassificationDocumentResponse(BaseModel):
    job_id: str = Field(..., description="O id do job de classificação (workflow_id-uuid)")
    workflow_id: str = Field(..., description="O id do documento classificado")
    document_id: str = Field(..., description="O id do documento que foi classificado")
    idempotency_key: str = Field(..., description="Chave de idempotência para evitar reprocessamento do mesmo documento")
    started_at: date = Field(..., description="Data em que o processamento do documento começou")
    document_classification: str = Field(..., description="Classificação do documento")
    job_status: str = Field(..., description="Estado técnico do job: pending, processing, completed ou failed")
    document_type: str | None = Field(None, description="Tipo do documento (sgs, bf, tp) depois de classificado")
    failure_reason: str = Field("", description="Motivo da falha, quando job_status = failed")

    @classmethod
    def from_output(cls, data: RequestDTOClassification) -> "ClassificationDocumentResponse":
        return cls(
            job_id=data.job_id,
            workflow_id=data.workflow_id,
            document_id=data.document_id,
            idempotency_key=data.idempotency_key,
            started_at=data.started_at,
            document_classification=data.document_classification,
            job_status=data.job_status,
            document_type=data.document_type,
            failure_reason=data.failure_reason,
        )
