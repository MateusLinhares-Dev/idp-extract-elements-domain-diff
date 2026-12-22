import logging
from collections.abc import Mapping
from typing import Any

from src.idp_parser_edge.shared.application.exceptions import JobLockedError, UnsupportedDocumentTypeError
from src.idp_parser_edge.shared.application.ports.outbound.classificacion_module_repository import (
    ClassificationJobRepository,
)
from src.idp_parser_edge.shared.application.ports.outbound.classification_mode_idp import (
    RegisterModeForReturnClassificationByIDP,
)
from src.idp_parser_edge.shared.application.ports.outbound.document_source import DocumentSource
from src.idp_parser_edge.shared.application.ports.outbound.document_strategy import DocumentStrategy
from src.idp_parser_edge.shared.application.ports.outbound.job_lock import JobLock
from src.idp_parser_edge.shared.application.ports.outbound.workflow_gateway import WorkflowGateway
from src.idp_parser_edge.shared.domain.classification import Classification
from src.idp_parser_edge.shared.domain.document import DocumentType
from src.idp_parser_edge.shared.domain.status import JobStatus

logger = logging.getLogger(__name__)


class ProcessClassificationJobUseCase:
    def __init__(
        self,
        *,
        repository: ClassificationJobRepository,
        lock: JobLock,
        document_source: DocumentSource,
        classifier: RegisterModeForReturnClassificationByIDP,
        strategies: Mapping[DocumentType, DocumentStrategy[Any]],
        workflow: WorkflowGateway,
    ) -> None:
        self._repository = repository
        self._lock = lock
        self._document_source = document_source
        self._classifier = classifier
        self._strategies = strategies
        self._workflow = workflow

    async def process(self, job_id: str) -> None:
        token = await self._lock.acquire(job_id)
        if token is None:
            raise JobLockedError(f"Job {job_id} já está sendo processado")
        try:
            await self._process_locked(job_id)
        finally:
            await self._lock.release(job_id, token)

    async def _process_locked(self, job_id: str) -> None:
        job = await self._repository.get(job_id)
        if job is None:
            logger.error("job=%s etapa=inicio erro=job não encontrado", job_id)
            return

        if job.job_status is JobStatus.PROCESSING:
            logger.warning("job=%s etapa=inicio retomando job interrompido routed=%s", job_id, job.routed)
        elif job.job_status is JobStatus.PENDING:
            job.start_processing()
            await self._repository.save(job)
        else:
            logger.info("job=%s etapa=inicio ignorado: job já está %s", job_id, job.job_status.value)
            return
        logger.info("job=%s workflow=%s etapa=inicio", job_id, job.workflow_id)

        try:
            await self._run(job)
            job.complete()
            logger.info("job=%s etapa=concluido", job_id)
        except Exception as error:
            await self._handle_failure(job, error)

        await self._repository.save(job)

    async def _run(self, job: Classification) -> None:
        document = await self._document_source.download(job.workflow_id, job.document_id)
        document_type = await self._classifier.send_idp_for_return_type_document(document)
        job.classify(document_type)
        logger.info("job=%s etapa=classificado tipo=%s", job.job_id, document_type.value)

        strategy = self._strategies.get(document_type)
        if strategy is None:
            raise UnsupportedDocumentTypeError(
                f"Ainda não existe estratégia de extração para documentos {document_type.value.upper()}"
            )
        extraction = await strategy.extract(document, job)
        logger.info("job=%s etapa=extraido", job.job_id)

        if not job.routed:
            await self._workflow.route_classification(job.workflow_id, document_type)
            job.mark_routed()
            await self._repository.save(job)
            logger.info("job=%s etapa=roteado", job.job_id)

        await strategy.submit(job.workflow_id, extraction)
        logger.info("job=%s etapa=enviado", job.job_id)

    async def _handle_failure(self, job: Classification, error: Exception) -> None:
        logger.error("job=%s workflow=%s etapa=falha", job.job_id, job.workflow_id, exc_info=error)
        job.fail(f"{type(error).__name__}: {error}")

        try:
            await self._workflow.report_failure(
                job.workflow_id,
                job.failure_reason,
                route_to_exception=not job.routed,
            )
        except Exception as report_error:
            logger.error(
                "job=%s etapa=falha não foi possível registrar o erro no SE Suite",
                job.job_id,
                exc_info=report_error,
            )
