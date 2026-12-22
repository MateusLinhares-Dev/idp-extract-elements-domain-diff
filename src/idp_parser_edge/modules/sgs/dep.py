from src.idp_parser_edge.modules.sgs.adapters.outbound.pdfplumber_parser import PdfPlumberSgsParser
from src.idp_parser_edge.modules.sgs.adapters.outbound.se_suite_form_writer import SeSuiteSgsFormWriter
from src.idp_parser_edge.modules.sgs.application.strategy import SgsStrategy
from src.idp_parser_edge.modules.sgs.config import SgsSettings
from src.idp_parser_edge.modules.sgs.domain.validation import SgsValidator
from src.idp_parser_edge.shared.adapters.outbound.se_suite.soap_client import SeSuiteWorkflowApi


def build_sgs_strategy(api: SeSuiteWorkflowApi, *, dry_run: bool) -> SgsStrategy:
    return SgsStrategy(
        parser=PdfPlumberSgsParser(),
        validator=SgsValidator(),
        writer=SeSuiteSgsFormWriter(api, SgsSettings(), dry_run=dry_run),
    )
