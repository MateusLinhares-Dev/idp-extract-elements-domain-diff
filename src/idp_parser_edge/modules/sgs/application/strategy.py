import logging
from dataclasses import replace

from src.idp_parser_edge.modules.sgs.application.ports import SgsFormWriter, SgsReportParser
from src.idp_parser_edge.modules.sgs.domain.report import SgsExtraction, report_date
from src.idp_parser_edge.modules.sgs.domain.validation import SgsValidator
from src.idp_parser_edge.shared.domain.classification import Classification
from src.idp_parser_edge.shared.domain.document import DocumentFile

logger = logging.getLogger(__name__)


class SgsStrategy:
    def __init__(self, *, parser: SgsReportParser, validator: SgsValidator, writer: SgsFormWriter) -> None:
        self._parser = parser
        self._validator = validator
        self._writer = writer

    async def extract(self, document: DocumentFile, job: Classification) -> SgsExtraction:
        report = await self._parser.parse(document.content)
        header = replace(report.header, data_relatorio=report_date(document.file_name, job.started_at))
        extraction = self._validator.validate(header, report.measurements)
        logger.info(
            "job=%s sgs status=%s medicoes=%s alertas=%s",
            job.job_id,
            extraction.status.value,
            len(extraction.results),
            len(extraction.alerts),
        )
        return extraction

    async def submit(self, workflow_id: str, extraction: SgsExtraction) -> None:
        await self._writer.write(workflow_id, extraction)
