"""Data models for immigration update tracking."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass(frozen=True)
class UpdateItem:
    """Represents a single update entry from a tracked source."""

    source: str
    title: str
    url: str
    published: Optional[datetime]
    summary: Optional[str] = None

    def unique_key(self) -> str:
        """Return a unique key that can be used to deduplicate entries."""

        # Prefer stable URLs if they are available. Fallback to title.
        return self.url or f"{self.source}:{self.title}"


@dataclass
class SourceResult:
    """Holds the results returned from a source fetch."""

    source_name: str
    source_url: str | None
    items: list[UpdateItem]
    errors: list[str]
