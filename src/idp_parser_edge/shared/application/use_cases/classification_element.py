from src.idp_parser_edge.shared.application.dto import (
    CreateClassificationDocumentDTO,
    RequestDTOClassification,
)
from src.idp_parser_edge.shared.application.exceptions import IdempotencyConflictError
from src.idp_parser_edge.shared.application.ports.outbound.classificacion_module_repository import (
    ClassificationJobRepository,
)
from src.idp_parser_edge.shared.application.ports.outbound.job_queue import JobQueue
from src.idp_parser_edge.shared.domain.classification import Classification
from src.idp_parser_edge.shared.domain.status import JobStatus


class ClassificationElementUseCase:
    def __init__(self, repository: ClassificationJobRepository, queue: JobQueue) -> None:
        self._repository = repository
        self._queue = queue

    async def classification(self, data: CreateClassificationDocumentDTO) -> RequestDTOClassification:
        new_job = Classification.create(
            consumer_id=data.consumer_id,
            workflow_id=data.workflow_id,
            document_id=data.document_id,
            idempotency_key=data.idempotency_key,
        )

        stored_job, created = await self._repository.save_if_absent(new_job)

        if not created and not stored_job.has_same_content(new_job):
            raise IdempotencyConflictError(
                f"A idempotency_key '{data.idempotency_key}' já foi usada com outro conteúdo"
            )

        if created:
            await self._queue.enqueue(str(stored_job.job_id))
        elif stored_job.job_status is JobStatus.FAILED:
            stored_job.retry()
            await self._repository.save(stored_job)
            await self._queue.enqueue(str(stored_job.job_id))

        return RequestDTOClassification.from_entity(stored_job)
