from typing import Protocol


class JobQueue(Protocol):
    async def enqueue(self, job_id: str) -> None:
        ...
