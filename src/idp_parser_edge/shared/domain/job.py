from dataclasses import dataclass
from uuid import UUID

@dataclass(frozen=True, slots=True, kw_only=True)
class JobID[T]:
    value: UUID
    workflow_id: T

    def __str__(self) -> str:
        return f"{self.workflow_id}-{self.value}"
