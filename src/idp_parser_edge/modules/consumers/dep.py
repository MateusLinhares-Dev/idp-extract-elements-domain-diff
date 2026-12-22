from functools import cache

from src.idp_parser_edge.modules.consumers.adapters.outbound.redis_consumer_repository import RedisConsumerRepository
from src.idp_parser_edge.modules.consumers.application.use_cases import ConsumerService
from src.idp_parser_edge.shared.config import get_settings
from src.idp_parser_edge.shared.dep import get_redis


@cache
def get_consumer_service() -> ConsumerService:
    return ConsumerService(
        RedisConsumerRepository(get_redis()),
        admin_secret=get_settings().auth_admin_secret.get_secret_value(),
    )
