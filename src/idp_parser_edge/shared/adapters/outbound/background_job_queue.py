from fastapi import BackgroundTasks

from src.idp_parser_edge.shared.application.ports.inbound.execute import ProcessClassificationJob


class BackgroundTaskJobQueue:
    def __init__(self, background_tasks: BackgroundTasks, processor: ProcessClassificationJob) -> None:
        self._background_tasks = background_tasks
        self._processor = processor

    async def enqueue(self, job_id: str) -> None:
        self._background_tasks.add_task(self._processor.process, job_id)
