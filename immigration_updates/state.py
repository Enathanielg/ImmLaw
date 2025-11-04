"""Persistent state handling for the immigration updates tracker."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Iterable, Set

from .models import UpdateItem


DEFAULT_STATE_PATH = Path(".immigration_updates_state.json")


@dataclass
class TrackerState:
    """Tracks which update items have already been seen."""

    seen_keys: Set[str]

    @classmethod
    def load(cls, path: Path = DEFAULT_STATE_PATH) -> "TrackerState":
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return cls(set(data.get("seen_keys", [])))
        return cls(set())

    def save(self, path: Path = DEFAULT_STATE_PATH) -> None:
        path.write_text(
            json.dumps({"seen_keys": sorted(self.seen_keys)}, indent=2),
            encoding="utf-8",
        )

    def filter_new_items(self, items: Iterable[UpdateItem]) -> list[UpdateItem]:
        new_items: list[UpdateItem] = []
        for item in items:
            key = item.unique_key()
            if key not in self.seen_keys:
                self.seen_keys.add(key)
                new_items.append(item)
        return new_items
