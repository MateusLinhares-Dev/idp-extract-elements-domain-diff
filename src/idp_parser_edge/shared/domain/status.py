from enum import Enum

class ClassificationStatus(Enum):
    UNCLASSIFIED = "unclassified"
    CLASSIFIED = "classified"
    RESTRICTED = "restricted"


class JobStatus(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
