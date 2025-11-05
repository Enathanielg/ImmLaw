from __future__ import annotations

import asyncio

import asyncpg

from .db import get_pool
from .adapters.federal_register import FederalRegisterAdapter


class AdapterRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, object] = {}

    def register(self, adapter: object) -> None:
        self._adapters[getattr(adapter, "id")] = adapter

    def get_all(self) -> list[object]:
        return list(self._adapters.values())

    def select(self, identifiers: list[str] | None) -> list[object]:
        if not identifiers:
            return self.get_all()
        return [self._adapters[i] for i in identifiers if i in self._adapters]


_registry = AdapterRegistry()
_registry.register(FederalRegisterAdapter())


async def _upsert_update(connection: asyncpg.Connection, normalized: dict) -> None:
    await connection.execute(
        """
        INSERT INTO update_item (title, teaser, published_at, canonical_url)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (canonical_url) DO UPDATE
        SET title = EXCLUDED.title,
            teaser = EXCLUDED.teaser,
            published_at = EXCLUDED.published_at
        """,
        normalized["title"],
        normalized.get("teaser"),
        normalized.get("published_at"),
        normalized["canonical_url"],
    )


async def _run_adapter(adapter: object) -> int:
    pool = await get_pool()
    index_items = await adapter.fetch_index()  # type: ignore[attr-defined]
    ingested = 0
    async with pool.acquire() as connection:
        for item in index_items:
            normalized = await adapter.normalize(item)  # type: ignore[attr-defined]
            await _upsert_update(connection, normalized)
            ingested += 1
    return ingested


async def run_refresh_async(adapter_ids: list[str]) -> int:
    adapters = _registry.select(adapter_ids)
    total = 0
    for adapter in adapters:
        total += await _run_adapter(adapter)
    return total


def run_refresh(adapter_ids: list[str]) -> int:
    return asyncio.run(run_refresh_async(adapter_ids))
