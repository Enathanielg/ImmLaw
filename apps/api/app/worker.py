from __future__ import annotations

import json
import os
import time

from redis import Redis

from .ingestion import run_refresh

_QUEUE = "refresh-queue"

redis = Redis(host=os.getenv("REDIS_HOST", "redis"), port=int(os.getenv("REDIS_PORT", "6379")), db=0)

_DEV_CRON_ENABLED = os.getenv("DEV_CRON_ENABLED", "true").lower() == "true"
_DEV_CRON_INTERVAL = int(os.getenv("DEV_CRON_INTERVAL", str(60 * 60 * 12)))
_last_cron = time.time()


def _maybe_run_cron() -> None:
    global _last_cron
    now = time.time()
    if not _DEV_CRON_ENABLED:
        return
    if now - _last_cron < _DEV_CRON_INTERVAL:
        return
    print("[cron] running scheduled refresh for all adapters")
    run_refresh([])
    _last_cron = now


if __name__ == "__main__":
    while True:
        item = redis.blpop(_QUEUE, timeout=5)
        if item:
            _, payload = item
            data = json.loads(payload)
            adapters = data.get("adapters") or []
            print(f"[worker] manual refresh requested for adapters: {adapters or 'all'}")
            run_refresh(adapters)
        _maybe_run_cron()
