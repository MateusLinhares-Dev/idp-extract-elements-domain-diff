import asyncio
import json

import httpx2
import pytest
from anthropic import AsyncAnthropicBedrockMantle

from src.idp_parser_edge.shared.adapters.outbound.bedrock_classifier import BedrockDocumentClassifier
from src.idp_parser_edge.shared.application.exceptions import UnclassifiableDocumentError
from src.idp_parser_edge.shared.domain.document import DocumentFile, DocumentType


def classifier_returning(output: dict, captured: list) -> BedrockDocumentClassifier:
    def handler(request: httpx2.Request) -> httpx2.Response:
        captured.append((str(request.url), json.loads(request.content)))
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "anthropic.claude-opus-5-5",
            "content": [{"type": "text", "text": json.dumps(output)}],
            "stop_reason": "end_turn", "stop_sequence": None,
            "usage": {"input_tokens": 100, "output_tokens": 20},
        })

    classifier = BedrockDocumentClassifier(
        region="sa-east-1", profile=None, model="anthropic.claude-opus-5-5",
        fallback_model="anthropic.claude-opus-4-8", effort="low",
    )
    classifier._client = AsyncAnthropicBedrockMantle(
        aws_region="sa-east-1", aws_access_key="teste", aws_secret_key="teste",
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )
    return classifier


def test_classifica_pdf_como_sgs():
    captured = []
    classifier = classifier_returning({"tipo": "sgs", "confianca": "alta", "justificativa": "tabelas Hoegh Giant Tank"}, captured)
    result = asyncio.run(classifier.send_idp_for_return_type_document(DocumentFile(file_name="sgs.pdf", content=b"%PDF-1.7")))

    assert result is DocumentType.SGS
    url, body = captured[0]
    assert url == "https://bedrock-mantle.sa-east-1.api.aws/anthropic/v1/messages"
    assert body["model"] == "anthropic.claude-opus-5-5"
    assert body["output_config"]["effort"] == "low"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["messages"][0]["content"][0]["type"] == "document"


def test_baixa_confianca_nao_roteia():
    classifier = classifier_returning({"tipo": "bf", "confianca": "baixa", "justificativa": "foto borrada"}, [])
    with pytest.raises(UnclassifiableDocumentError):
        asyncio.run(classifier.send_idp_for_return_type_document(DocumentFile(file_name="x.png", content=b"\x89PNG....")))


def test_formato_nao_suportado():
    classifier = classifier_returning({}, [])
    with pytest.raises(UnclassifiableDocumentError, match="não suportado"):
        asyncio.run(classifier.send_idp_for_return_type_document(DocumentFile(file_name="a.docx", content=b"PK\x03\x04")))
