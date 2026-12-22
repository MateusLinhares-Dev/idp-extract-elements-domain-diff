from src.idp_parser_edge.shared.application.dto import RequestDTOClassification
from src.idp_parser_edge.shared.application.exceptions import NotFoundError
from src.idp_parser_edge.shared.application.ports.outbound.classificacion_module_repository import (
    ClassificationJobRepository,
)


class GetClassificationJobUseCase:
    def __init__(self, repository: ClassificationJobRepository) -> None:
        self._repository = repository

    async def get_job(self, job_id: str, consumer_id: str) -> RequestDTOClassification:
        job = await self._repository.get(job_id)

        if job is None or job.consumer_id != consumer_id:
            raise NotFoundError(f"Job '{job_id}' não encontrado")

        return RequestDTOClassification.from_entity(job)
