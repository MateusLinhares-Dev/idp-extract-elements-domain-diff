from src.idp_parser_edge.shared.application.ports.inbound.execute import MergeDocumentAndClassification
from src.idp_parser_edge.shared.application.use_cases.classification_element import ClassificationElementUseCase


def get_classification_use_case() -> MergeDocumentAndClassification:
    return ClassificationElementUseCase()
