from typing import Annotated

from fastapi import APIRouter, Depends, status

from src.idp_parser_edge.modules.consumers.adapters.inbound.auth import require_permission
from src.idp_parser_edge.modules.consumers.application.dto import ConsumerDTO
from src.idp_parser_edge.modules.consumers.domain.consumer import Permission
from src.idp_parser_edge.shared.adapters.inbound.schemas import (
    ClassificationDocumentRequest,
    ClassificationDocumentResponse,
)
from src.idp_parser_edge.shared.application.ports.inbound.execute import (
    GetClassificationJob,
    MergeDocumentAndClassification,
)
from src.idp_parser_edge.shared.application.use_cases.commom import execute_process
from src.idp_parser_edge.shared.dep import get_classification_use_case, get_job_use_case

router = APIRouter(prefix="/idp", tags=["IDP"])
health_router = APIRouter(tags=["Health"])


@router.post("/process", status_code=status.HTTP_202_ACCEPTED)
async def process_document(
    body: ClassificationDocumentRequest,
    consumer: Annotated[ConsumerDTO, Depends(require_permission(Permission.IDP_PROCESS))],
    use_case: Annotated[MergeDocumentAndClassification, Depends(get_classification_use_case)],
) -> ClassificationDocumentResponse:
    output = await execute_process(use_case, body.to_input(consumer.consumer_id))
    return ClassificationDocumentResponse.from_output(output)


@router.get("/jobs/{job_id}", status_code=status.HTTP_200_OK)
async def get_job(
    job_id: str,
    consumer: Annotated[ConsumerDTO, Depends(require_permission(Permission.IDP_READ))],
    use_case: Annotated[GetClassificationJob, Depends(get_job_use_case)],
) -> ClassificationDocumentResponse:
    output = await use_case.get_job(job_id, consumer.consumer_id)
    return ClassificationDocumentResponse.from_output(output)


@health_router.get("/health", status_code=status.HTTP_200_OK)
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
