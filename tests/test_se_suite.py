import asyncio
import base64

import httpx
import pytest

from src.idp_parser_edge.shared.adapters.outbound.se_suite.document_source import SeSuiteDocumentSource
from src.idp_parser_edge.shared.adapters.outbound.se_suite.soap_client import (
    SeSuiteError,
    SeSuiteSoapClient,
    SeSuiteWorkflowApi,
)


def soap_response(inner: str) -> bytes:
    return (
        '<SOAP-ENV:Envelope xmlns:SOAP-ENV="http://schemas.xmlsoap.org/soap/envelope/">'
        f"<SOAP-ENV:Body>{inner}</SOAP-ENV:Body></SOAP-ENV:Envelope>"
    ).encode()


def client(handler, *, dry_run=False) -> SeSuiteSoapClient:
    return SeSuiteSoapClient(
        base_url="https://se.exemplo.com",
        ws_path="/apigateway/se/ws",
        token="tok",
        timeout=5,
        dry_run=dry_run,
        transport=httpx.MockTransport(handler),
    )


def test_download_decodifica_binfile():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"], seen["action"], seen["auth"] = str(request.url), request.headers["SOAPAction"], request.headers["Authorization"]
        seen["body"] = request.content.decode()
        b64 = base64.b64encode(b"%PDF-1.7 conteudo").decode()
        return httpx.Response(200, content=soap_response(
            f"<ns1:downloadEletronicFileResponse xmlns:ns1='urn:document'><return><item><NMFILE>sgs.pdf</NMFILE><BINFILE>{b64}</BINFILE></item></return></ns1:downloadEletronicFileResponse>"
        ))

    document = asyncio.run(SeSuiteDocumentSource(client(handler)).download("WF-1", "DOC-9"))
    assert document.file_name == "sgs.pdf" and document.content.startswith(b"%PDF")
    assert seen["url"].endswith("/apigateway/se/ws/dc_ws.php")
    assert seen["action"] == "urn:document#downloadEletronicFile" and seen["auth"] == "tok"
    assert "<urn:iddocument>DOC-9</urn:iddocument>" in seen["body"]


def test_status_failure_vira_erro():
    def handler(request):
        return httpx.Response(200, content=soap_response(
            "<executeActivityResponse><Status>FAILURE</Status><Code>-1</Code><Detail>Atividade não encontrada</Detail></executeActivityResponse>"
        ))

    with pytest.raises(SeSuiteError, match="Atividade não encontrada"):
        asyncio.run(SeSuiteWorkflowApi(client(handler)).execute_activity("WF-1", "ATV", "1"))


def test_valores_sao_escapados_no_envelope():
    bodies = []

    def handler(request):
        bodies.append(request.content.decode())
        return httpx.Response(200, content=soap_response("<r><Status>SUCCESS</Status></r>"))

    asyncio.run(SeSuiteWorkflowApi(client(handler)).edit_entity_record("WF-1", "form", {"log": "a<b & c"}))
    assert "a&lt;b &amp; c" in bodies[0]


def test_dry_run_nao_envia_escrita():
    def handler(request):
        raise AssertionError("não deveria chamar o SE em dry-run")

    asyncio.run(SeSuiteWorkflowApi(client(handler, dry_run=True)).execute_activity("WF-1", "ATV", "1"))
