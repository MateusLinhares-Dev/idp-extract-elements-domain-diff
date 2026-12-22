import base64
import binascii
import xml.etree.ElementTree as ET

from src.idp_parser_edge.shared.adapters.outbound.se_suite.soap_client import (
    DOCUMENT,
    FORM,
    SeSuiteError,
    SeSuiteSoapClient,
    find_text,
    local_name,
)
from src.idp_parser_edge.shared.domain.document import DocumentFile

_SUPPORTED_EXTENSIONS = (".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp")


class SeSuiteDocumentSource:
    def __init__(
        self,
        soap: SeSuiteSoapClient,
        *,
        user_id: str = "",
        file_table_id: str = "",
        file_table_filter_field: str = "",
        file_table_document_field: str = "",
    ) -> None:
        self._soap = soap
        self._user_id = user_id or None
        self._table_id = file_table_id
        self._filter_field = file_table_filter_field
        self._document_field = file_table_document_field

    async def download(self, workflow_id: str, document_id: str) -> DocumentFile:
        iddocument = await self._find_document_id(workflow_id) if self._table_id else document_id
        result = await self._soap.call(
            DOCUMENT,
            "downloadEletronicFile",
            [("urn:iddocument", iddocument), ("urn:iduser", self._user_id)],
            writes=False,
        )
        assert result is not None
        return _pick_file(result, iddocument)

    async def _find_document_id(self, workflow_id: str) -> str:
        result = await self._soap.call(
            FORM,
            "getTableRecord",
            [
                ("urn:TableID", self._table_id),
                (
                    "urn:TableFieldList",
                    [
                        (
                            "urn:TableField",
                            [("urn:TableFieldID", self._filter_field), ("urn:TableFieldValue", workflow_id)],
                        )
                    ],
                ),
            ],
            writes=False,
        )
        assert result is not None
        value = _find_field(result, self._document_field)
        if not value:
            raise SeSuiteError(
                f"getTableRecord: nenhum registro de {self._table_id} com {self._document_field} para o workflow"
            )
        return value


def _find_field(result: ET.Element, field_id: str) -> str | None:
    for element in result.iter():
        children = {local_name(child): (child.text or "").strip() for child in element}
        if children.get("TableFieldID") == field_id and children.get("TableFieldValue"):
            return children["TableFieldValue"]
        if local_name(element) == field_id and (element.text or "").strip():
            return (element.text or "").strip()
    return None


def _pick_file(result: ET.Element, iddocument: str) -> DocumentFile:
    error = find_text(result, "ERROR")
    if error:
        raise SeSuiteError(f"downloadEletronicFile: {error}")

    candidates: list[DocumentFile] = []
    for item in result.iter():
        names = {local_name(child): child for child in item}
        if "BINFILE" not in names:
            continue
        file_name = (names["NMFILE"].text or "").strip() if "NMFILE" in names else f"{iddocument}.pdf"
        try:
            content = base64.b64decode(names["BINFILE"].text or "", validate=False)
        except binascii.Error as decode_error:
            raise SeSuiteError(f"downloadEletronicFile: BINFILE inválido em {file_name}") from decode_error
        if content:
            candidates.append(DocumentFile(file_name=file_name, content=content))

    if not candidates:
        raise SeSuiteError(f"downloadEletronicFile: documento {iddocument} sem arquivo eletrônico")
    supported = [f for f in candidates if f.file_name.lower().endswith(_SUPPORTED_EXTENSIONS)]
    return (supported or candidates)[0]
