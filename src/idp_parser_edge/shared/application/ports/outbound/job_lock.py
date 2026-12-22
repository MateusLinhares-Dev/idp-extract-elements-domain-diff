from typing import Protocol


class JobLock(Protocol):
    async def acquire(self, job_id: str) -> str | None:
        ...

    async def release(self, job_id: str, token: str) -> None:
        ...
