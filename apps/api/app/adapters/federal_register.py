from __future__ import annotations

from typing import Any

import httpx

FR_ENDPOINT = "https://www.federalregister.gov/api/v1/documents.json"
AGENCIES = [
    "DEPARTMENT OF HOMELAND SECURITY",
    "DEPARTMENT OF JUSTICE",
    "DEPARTMENT OF STATE",
]
DOCUMENT_TYPES = ["RULE", "PROPOSED_RULE", "NOTICE"]


class FederalRegisterAdapter:
    id = "federal-register"

    async def fetch_index(self) -> list[dict[str, Any]]:
        params = {
            "per_page": 50,
            "order": "newest",
        }
        for agency in AGENCIES:
            params.setdefault("conditions[agencies][]", []).append(agency)
        for doc_type in DOCUMENT_TYPES:
            params.setdefault("conditions[type][]", []).append(doc_type)
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(FR_ENDPOINT, params=params)
            response.raise_for_status()
        payload = response.json()
        return list(payload.get("results", []))

    async def normalize(self, item: dict[str, Any]) -> dict[str, Any]:
        title = item.get("title", "Untitled Federal Register Document")
        teaser = item.get("abstract") or (item.get("excerpts") or "")
        published_at = item.get("publication_date")
        pdf_url = item.get("pdf_url")
        html_url = item.get("html_url")
        canonical_url = pdf_url or html_url
        return {
            "title": title,
            "teaser": teaser,
            "published_at": published_at,
            "canonical_url": canonical_url,
        }
