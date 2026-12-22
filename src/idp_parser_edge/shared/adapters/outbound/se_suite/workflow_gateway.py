from src.idp_parser_edge.shared.adapters.outbound.se_suite.soap_client import SeSuiteError, SeSuiteWorkflowApi
from src.idp_parser_edge.shared.config import Settings
from src.idp_parser_edge.shared.domain.document import DocumentType


class SeSuiteWorkflowGateway:
    def __init__(self, api: SeSuiteWorkflowApi, settings: Settings) -> None:
        self._api = api
        self._settings = settings

    async def route_classification(self, workflow_id: str, document_type: DocumentType) -> None:
        action = self._settings.action_for(document_type)
        activity = self._settings.se_classification_activity_id
        if (not activity or not action) and not self._settings.se_dry_run:
            raise SeSuiteError(
                f"Configure SE_CLASSIFICATION_ACTIVITY_ID e SE_ACTION_{document_type.name} para rotear o workflow"
            )
        await self._api.execute_activity(workflow_id, activity, action)

    async def report_failure(self, workflow_id: str, message: str, *, route_to_exception: bool) -> None:
        settings = self._settings
        if settings.se_form_entity_id and settings.se_log_attribute_id:
            await self._api.edit_entity_record(
                workflow_id, settings.se_form_entity_id, {settings.se_log_attribute_id: message}
            )
        if route_to_exception and settings.se_classification_activity_id and settings.se_action_exception:
            await self._api.execute_activity(
                workflow_id, settings.se_classification_activity_id, settings.se_action_exception
            )
