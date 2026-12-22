import base64
import logging
from typing import Literal

from anthropic import AsyncAnthropicBedrockMantle, BetaRefusalFallbackMiddleware
from pydantic import BaseModel, Field

from src.idp_parser_edge.shared.application.exceptions import UnclassifiableDocumentError
from src.idp_parser_edge.shared.domain.document import DocumentFile, DocumentType

logger = logging.getLogger(__name__)

_MAX_PDF_BYTES = 20 * 1024 * 1024
_MAX_IMAGE_BYTES = 5 * 1024 * 1024

_SYSTEM_PROMPT = """\
Você classifica documentos anexados a um processo da EDGE (setor de energia e gás natural). \
O resultado decide qual ramo do workflow o documento segue, então um erro manda o documento \
para a equipe errada.

Tipos:
- sgs: relatório SGS de qualidade de GNL. PDF nativo com cabeçalho (CLIENTE, TERMINAL, LOCAL) \
e tabelas por tanque ("Hoegh Giant Tank N - Summary" / "Onboard Quality") com composição em mol% \
(Methane, Ethane, Propane...), Total, GHV, Wobbe Index e LNG Density.
- bf: resultado de bafômetro (etilômetro). Foto ou imagem do visor ou do comprovante do aparelho, \
com resultado (Acusado / Não acusado ou teor alcoólico), data, hora, número do teste e aparelho.
- tp: tíquete de pesagem de balança (ex.: Comportce, Comportce Santos, LD Celulose / Trennir), \
com peso bruto, tara, líquido, veículo/placa, motorista, transportadora, produto ou nota fiscal.
- desconhecido: nenhum dos tipos acima, documento ilegível ou sem evidência suficiente.

Classifique apenas pelo conteúdo do documento; o nome do arquivo é só um indício. \
Se não houver evidência clara de um tipo, responda desconhecido."""


class _ClassifierOutput(BaseModel):
    tipo: Literal["sgs", "bf", "tp", "desconhecido"]
    confianca: Literal["alta", "media", "baixa"]
    justificativa: str = Field(description="Uma frase citando a evidência usada")


def _content_block(document: DocumentFile) -> dict:
    data = document.content
    if data.startswith(b"%PDF"):
        if len(data) > _MAX_PDF_BYTES:
            raise UnclassifiableDocumentError(f"PDF {document.file_name} maior que 20 MB")
        return {
            "type": "document",
            "source": {"type": "base64", "media_type": "application/pdf", "data": base64.b64encode(data).decode()},
        }

    if data.startswith(b"\x89PNG"):
        media_type = "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        media_type = "image/jpeg"
    elif data.startswith(b"GIF8"):
        media_type = "image/gif"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        media_type = "image/webp"
    else:
        raise UnclassifiableDocumentError(f"Formato de {document.file_name} não suportado (use PDF, PNG, JPEG, GIF ou WEBP)")

    if len(data) > _MAX_IMAGE_BYTES:
        raise UnclassifiableDocumentError(f"Imagem {document.file_name} maior que 5 MB")
    return {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": base64.b64encode(data).decode()}}


class BedrockDocumentClassifier:
    def __init__(
        self,
        *,
        region: str,
        profile: str | None,
        model: str,
        fallback_model: str,
        effort: str,
    ) -> None:
        self._client = AsyncAnthropicBedrockMantle(
            aws_region=region,
            aws_profile=profile,
            middleware=[BetaRefusalFallbackMiddleware([{"model": fallback_model}])],
        )
        self._model = model
        self._effort = effort

    async def send_idp_for_return_type_document(self, document: DocumentFile) -> DocumentType:
        response = await self._client.beta.messages.parse(
            model=self._model,
            max_tokens=2048,
            system=_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": [
                        _content_block(document),
                        {"type": "text", "text": f"Nome do arquivo: {document.file_name}\nClassifique o documento."},
                    ],
                }
            ],
            output_format=_ClassifierOutput,
            output_config={"effort": self._effort},
        )

        if response.stop_reason == "refusal":
            raise UnclassifiableDocumentError("O modelo recusou classificar o documento")
        if response.stop_reason == "max_tokens" or response.parsed_output is None:
            raise UnclassifiableDocumentError("Resposta do classificador incompleta")

        result = response.parsed_output
        logger.info(
            "idp tipo=%s confianca=%s modelo=%s tokens_in=%s tokens_out=%s",
            result.tipo,
            result.confianca,
            response.model,
            response.usage.input_tokens,
            response.usage.output_tokens,
        )
        if result.tipo == "desconhecido" or result.confianca == "baixa":
            raise UnclassifiableDocumentError(
                f"Documento não classificado com segurança ({result.tipo}, confiança {result.confianca}): "
                f"{result.justificativa}"
            )
        return DocumentType(result.tipo)
