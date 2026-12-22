import json
from datetime import datetime

from redis.asyncio import Redis

from src.idp_parser_edge.modules.consumers.domain.consumer import Consumer

_INDEX = "idp:consumers"


def _key(consumer_id: str) -> str:
    return f"idp:consumer:{consumer_id}"


def _to_json(consumer: Consumer) -> str:
    return json.dumps(
        {
            "consumer_id": consumer.consumer_id,
            "name": consumer.name,
            "secret_hash": consumer.secret_hash,
            "permissions": sorted(p.value for p in consumer.permissions),
            "status": consumer.status.value,
            "created_at": consumer.created_at.isoformat(),
        }
    )


def _from_json(raw: str) -> Consumer:
    data = json.loads(raw)
    return Consumer(
        consumer_id=data["consumer_id"],
        name=data["name"],
        secret_hash=data["secret_hash"],
        permissions=frozenset(data["permissions"]),
        status=data["status"],
        created_at=datetime.fromisoformat(data["created_at"]),
    )


class RedisConsumerRepository:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def save(self, consumer: Consumer) -> None:
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.set(_key(consumer.consumer_id), _to_json(consumer))
            pipe.sadd(_INDEX, consumer.consumer_id)
            await pipe.execute()

    async def get(self, consumer_id: str) -> Consumer | None:
        raw = await self._redis.get(_key(consumer_id))
        return _from_json(raw) if raw else None

    async def list_all(self) -> list[Consumer]:
        ids = sorted(await self._redis.smembers(_INDEX))
        if not ids:
            return []
        raws = await self._redis.mget([_key(i) for i in ids])
        consumers = [_from_json(raw) for raw in raws if raw]
        return sorted(consumers, key=lambda c: c.created_at)
