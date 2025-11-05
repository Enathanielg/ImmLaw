from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .db import init_db, get_pool
from .queue import enqueue_refresh

app = FastAPI(title="Immigration Updates API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup() -> None:
    await init_db()


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


class RefreshRequest(BaseModel):
    adapters: list[str] | None = None


@app.post("/refresh")
async def refresh(request: RefreshRequest) -> dict[str, str]:
    job_id = enqueue_refresh(request.adapters or [])
    return {"job_id": job_id, "status": "queued"}


@app.get("/updates")
async def updates(since: str | None = None, limit: int = 20, offset: int = 0) -> list[dict]:
    pool = await get_pool()
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT id, title, teaser, published_at, canonical_url
            FROM update_item
            ORDER BY published_at DESC NULLS LAST
            LIMIT $1 OFFSET $2
            """,
            limit,
            offset,
        )
    return [dict(row) for row in rows]
