import logging
from decimal import Decimal

from src.idp_parser_edge.modules.sgs.config import SgsSettings
from src.idp_parser_edge.modules.sgs.domain.report import GRID_VALUE_FIELDS, MeasurementResult, SgsExtraction
from src.idp_parser_edge.shared.adapters.outbound.se_suite.soap_client import SeSuiteError, SeSuiteWorkflowApi

logger = logging.getLogger(__name__)

_ALERTS_MAX_LENGTH = 4000


class SeSuiteSgsFormWriter:
    def __init__(self, api: SeSuiteWorkflowApi, settings: SgsSettings, *, dry_run: bool) -> None:
        self._api = api
        self._settings = settings
        self._dry_run = dry_run

    async def write(self, workflow_id: str, extraction: SgsExtraction) -> None:
        s = self._settings
        action = s.action_reliable if extraction.reliable else s.action_unreliable
        missing = [
            name
            for name, value in {
                "SGS_ENTITY_ID": s.entity_id,
                "SGS_GRID_RELATIONSHIP_ID": s.grid_relationship_id,
                "SGS_ACTIVITY_ID": s.activity_id,
                "SGS_ACTION_RELIABLE / SGS_ACTION_UNRELIABLE": action,
            }.items()
            if not value
        ]
        if missing and not self._dry_run:
            raise SeSuiteError(f"Configure {', '.join(missing)} para gravar o SGS")

        header = {
            s.field_id("cliente"): extraction.header.cliente,
            s.field_id("terminal"): extraction.header.terminal,
            s.field_id("local"): extraction.header.local,
            s.field_id("data_relatorio"): extraction.header.data_relatorio,
            s.field_id("status_extracao"): extraction.status.value,
            s.field_id("alertas"): "\n".join(extraction.alerts)[:_ALERTS_MAX_LENGTH],
        }
        await self._api.edit_entity_record(workflow_id, s.entity_id, {k: v for k, v in header.items() if v is not None})

        await self._api.clear_child_entity_records(workflow_id, s.entity_id, s.grid_relationship_id)
        for result in extraction.results:
            await self._api.new_child_entity_record(
                workflow_id, s.entity_id, s.grid_relationship_id, self._row(result)
            )

        await self._api.execute_activity(workflow_id, s.activity_id, action)
        logger.info(
            "sgs gravado workflow=%s status=%s linhas=%s confiavel=%s",
            workflow_id,
            extraction.status.value,
            len(extraction.results),
            extraction.reliable,
        )

    def _row(self, result: MeasurementResult) -> dict[str, str]:
        s = self._settings
        m = result.measurement
        row = {
            s.field_id("titulo"): m.titulo,
            s.field_id("tank"): str(m.tank),
            s.field_id("data_referencia"): m.data_referencia,
            s.field_id("validacao"): result.summary(),
        }
        for key in GRID_VALUE_FIELDS:
            value = m.value(key)
            if value is not None:
                row[s.field_id(key)] = self._decimal(value)
        if m.lng_density_temperature is not None:
            row[s.field_id("lng_density_temperature")] = self._decimal(m.lng_density_temperature)
        return row

    def _decimal(self, value: Decimal) -> str:
        return format(value, "f").replace(".", self._settings.decimal_separator)
