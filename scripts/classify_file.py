import asyncio
import sys
from pathlib import Path

from src.idp_parser_edge.shared.adapters.outbound.bedrock_classifier import BedrockDocumentClassifier
from src.idp_parser_edge.shared.config import get_settings
from src.idp_parser_edge.shared.domain.document import DocumentFile


async def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("Aponte onde está o sample para extração, exemplo: /samples/arquivo.pdf")
    path = Path(sys.argv[1])
    settings = get_settings()
    classifier = BedrockDocumentClassifier(
        region=settings.aws_region,
        profile=settings.aws_profile,
        model=settings.bedrock_model,
        fallback_model=settings.bedrock_fallback_model,
        effort=settings.bedrock_effort,
    )
    document_type = await classifier.send_idp_for_return_type_document(
        DocumentFile(file_name=path.name, content=path.read_bytes())
    )
    print(f"{path.name}: {document_type.value}")


if __name__ == "__main__":
    asyncio.run(main())
