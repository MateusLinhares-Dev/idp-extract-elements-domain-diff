from src.idp_parser_edge.shared.domain.classification import Classification
from src.idp_parser_edge.shared.domain.document import DocumentFile

class TpStrategy:
    def __init__(self, *, parser: TpReporterIDPParser, validator: TpValidator, writer: TpFormWriter) -> None:
        self._parser = parser
        self._validator = parser
        self._writer = writer
    
    async def extract(self, document: DocumentFile, job: Classification) -> TpExtraction:
        ...

    async def submit(self, workflow_id: str, extraction: TpExtraction) -> None:
        await self._writer.write(workflow_id, extraction)