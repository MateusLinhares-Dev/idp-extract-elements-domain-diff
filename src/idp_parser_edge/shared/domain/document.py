from dataclasses import dataclass
from enum import Enum


class DocumentType(Enum):
    SGS = "sgs"
    BF = "bf"
    TP = "tp"


@dataclass(frozen=True, slots=True, kw_only=True)
class DocumentFile:
    file_name: str
    content: bytes
