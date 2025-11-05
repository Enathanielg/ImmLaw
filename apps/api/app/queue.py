from __future__ import annotations

import json
import os
import uuid

from redis import Redis

_QUEUE_NAME = "refresh-queue"

redis = Redis(host=os.getenv("REDIS_HOST", "redis"), port=int(os.getenv("REDIS_PORT", "6379")), db=0)


def enqueue_refresh(adapters: list[str]) -> str:
    job_id = str(uuid.uuid4())
    payload = {"job_id": job_id, "adapters": adapters}
    redis.rpush(_QUEUE_NAME, json.dumps(payload))
    return job_id
