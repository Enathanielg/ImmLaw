from __future__ import annotations

import os
from typing import Optional

import asyncpg

_DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://imm:imm@db:5432/imm")
_pool: Optional[asyncpg.Pool] = None

SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE TABLE IF NOT EXISTS update_item (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  title text NOT NULL,
  teaser text,
  published_at timestamptz,
  canonical_url text NOT NULL UNIQUE,
  created_at timestamptz DEFAULT now()
);
"""


async def init_db() -> None:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(_DATABASE_URL)
    async with _pool.acquire() as connection:
        await connection.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto;")
        await connection.execute(SCHEMA_SQL)


async def get_pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("Database pool not initialized")
    return _pool
