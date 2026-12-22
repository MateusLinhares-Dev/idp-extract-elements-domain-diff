import asyncio
import json
import logging

from src.idp_parser_edge.shared.config import get_settings
from src.idp_parser_edge.shared.dep import get_process_use_case

logging.getLogger().setLevel(get_settings().log_level)
logger = logging.getLogger(__name__)

_loop = asyncio.new_event_loop()
asyncio.set_event_loop(_loop)


def handler(event: dict, context: object) -> dict:
    use_case = get_process_use_case()
    for record in event.get("Records", []):
        job_id = json.loads(record["Sns"]["Message"])["job_id"]
        logger.info("job=%s etapa=recebido_sns", job_id)
        _loop.run_until_complete(use_case.process(job_id))
    return {"ok": True}
