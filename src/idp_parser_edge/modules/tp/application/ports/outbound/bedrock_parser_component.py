from typing import Protocol
from src.idp_parser_edge.shared.domain.document import DocumentFile

class BedrockParserComponentContract(Protocol):
    def parser_tp_for_return_data_compacted(self, document: DocumentFile) -> ParserTpDocument: ...