from typing import Protocol

from src.idp_parser_edge.shared.domain.document import DocumentFile, DocumentType


class RegisterModeForReturnClassificationByIDP(Protocol):
    async def send_idp_for_return_type_document(self, document: DocumentFile) -> DocumentType: ...
