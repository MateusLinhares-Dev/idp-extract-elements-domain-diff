from typing import Annotated

from fastapi import APIRouter, Depends, status

from src.idp_parser_edge.shared.adapters.inbound.schemas import (
    ClassificationDocumentRequest,
    ClassificationDocumentResponse,
)
from src.idp_parser_edge.shared.application.ports.inbound.execute import MergeDocumentAndClassification
from src.idp_parser_edge.shared.application.use_cases.commom import execute_process
from src.idp_parser_edge.shared.dep import get_classification_use_case

router = APIRouter(prefix="/geral", tags=["Geral"])


@router.post("/classificacao-documento", status_code=status.HTTP_200_OK)
async def classification_document(
    body: ClassificationDocumentRequest,
    use_case: Annotated[MergeDocumentAndClassification, Depends(get_classification_use_case)],
) -> ClassificationDocumentResponse:
    output = await execute_process(use_case, body.to_input())
    return ClassificationDocumentResponse.from_output(output)


@router.post("/health", status_code=status.HTTP_200_OK)
async def health_check():
    return {"status": "ok"}
