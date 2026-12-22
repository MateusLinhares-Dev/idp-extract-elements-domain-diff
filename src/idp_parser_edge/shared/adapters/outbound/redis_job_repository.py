import json
import secrets
from datetime import date
from uuid import UUID

from redis.asyncio import Redis

from src.idp_parser_edge.shared.domain.classification import Classification
from src.idp_parser_edge.shared.domain.job import JobID

_SAVE_IF_ABSENT = """
local existing = redis.call('GET', KEYS[1])
if existing then
  return existing
end
redis.call('SET', KEYS[1], ARGV[1], 'EX', ARGV[3])
redis.call('SET', KEYS[2], ARGV[2], 'EX', ARGV[3])
return false
"""

_RELEASE_LOCK = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
  return redis.call('DEL', KEYS[1])
end
return 0
"""


def _job_key(job_id: str) -> str:
    return f"idp:job:{job_id}"


def _to_json(job: Classification) -> str:
    return json.dumps(
        {
            "job_uuid": str(job.job_id.value),
            "consumer_id": job.consumer_id,
            "workflow_id": job.workflow_id,
            "document_id": job.document_id,
            "idempotency_key": job.idempotency_key,
            "started_at": job.started_at.isoformat(),
            "status": job.status.value,
            "job_status": job.job_status.value,
            "description": job.description,
            "document_type": job.document_type.value if job.document_type else None,
            "routed": job.routed,
            "failure_reason": job.failure_reason,
        }
    )


def _from_json(raw: str) -> Classification:
    data = json.loads(raw)
    return Classification(
        job_id=JobID(value=UUID(data["job_uuid"]), workflow_id=data["workflow_id"]),
        consumer_id=data["consumer_id"],
        workflow_id=data["workflow_id"],
        document_id=data["document_id"],
        idempotency_key=data["idempotency_key"],
        started_at=date.fromisoformat(data["started_at"]),
        status=data["status"],
        job_status=data["job_status"],
        description=data["description"],
        document_type=data["document_type"],
        routed=data["routed"],
        failure_reason=data["failure_reason"],
    )


class RedisJobRepository:
    def __init__(self, redis: Redis, *, ttl_seconds: int, lock_ttl_seconds: int) -> None:
        self._redis = redis
        self._ttl = ttl_seconds
        self._lock_ttl = lock_ttl_seconds
        self._save_if_absent = redis.register_script(_SAVE_IF_ABSENT)
        self._release_lock = redis.register_script(_RELEASE_LOCK)

    async def save_if_absent(self, job: Classification) -> tuple[Classification, bool]:
        job_id = str(job.job_id)
        existing_id = await self._save_if_absent(
            keys=[f"idp:idem:{job.consumer_id}:{job.idempotency_key}", _job_key(job_id)],
            args=[job_id, _to_json(job), self._ttl],
        )
        if existing_id is None:
            return job, True

        existing = await self.get(existing_id)
        if existing is None:
            raise RuntimeError(f"Chave de idempotência aponta para job inexistente: {existing_id}")
        return existing, False

    async def get(self, job_id: str) -> Classification | None:
        raw = await self._redis.get(_job_key(job_id))
        return _from_json(raw) if raw else None

    async def save(self, job: Classification) -> None:
        await self._redis.set(_job_key(str(job.job_id)), _to_json(job), ex=self._ttl)

    async def acquire(self, job_id: str) -> str | None:
        token = secrets.token_hex(16)
        acquired = await self._redis.set(f"idp:lock:{job_id}", token, nx=True, ex=self._lock_ttl)
        return token if acquired else None

    async def release(self, job_id: str, token: str) -> None:
        await self._release_lock(keys=[f"idp:lock:{job_id}"], args=[token])
