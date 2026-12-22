from typing import Protocol

from src.idp_parser_edge.modules.sgs.domain.report import SgsExtraction, SgsReport


class SgsReportParser(Protocol):
    async def parse(self, content: bytes) -> SgsReport:
        ...


class SgsFormWriter(Protocol):
    async def write(self, workflow_id: str, extraction: SgsExtraction) -> None:
        ...
