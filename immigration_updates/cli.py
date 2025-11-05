"""Command line interface for the immigration updates tracker."""

from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Iterable

from .models import SourceResult, UpdateItem
from .sources import DEFAULT_SOURCES
from .state import DEFAULT_STATE_PATH, TrackerState


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch recent immigration law updates from EOIR, USCIS, and related sources.",
    )
    parser.add_argument(
        "--sources",
        nargs="*",
        choices=sorted(DEFAULT_SOURCES.keys()),
        help="Specific sources to query (default: all)",
    )
    parser.add_argument(
        "--since",
        type=int,
        metavar="DAYS",
        help="Only show items published within the last DAYS days.",
    )
    parser.add_argument(
        "--max-items",
        type=int,
        metavar="N",
        help="Limit output to the N newest items per source.",
    )
    parser.add_argument(
        "--state-file",
        type=Path,
        default=DEFAULT_STATE_PATH,
        help="Path to the JSON file used to store seen updates (default: %(default)s).",
    )
    parser.add_argument(
        "--no-state",
        action="store_true",
        help="Do not persist state; show all fetched items every time.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output instead of human-readable text.",
    )
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    selected_keys = args.sources or list(DEFAULT_SOURCES.keys())
    sources = [DEFAULT_SOURCES[key] for key in selected_keys]

    if args.no_state:
        state = TrackerState(set())
    else:
        state = TrackerState.load(args.state_file)

    since_dt = None
    if args.since:
        since_dt = datetime.now(timezone.utc) - timedelta(days=args.since)

    results: list[SourceResult] = []
    for source in sources:
        result = source.fetch()
        items = _filter_items(result.items, since_dt, args.max_items)
        if args.no_state:
            result = SourceResult(result.source_name, result.source_url, items, result.errors)
        else:
            new_items = state.filter_new_items(items)
            result = SourceResult(result.source_name, result.source_url, new_items, result.errors)
        results.append(result)

    if not args.no_state:
        state.save(args.state_file)

    if args.json:
        print(_results_to_json(results))
    else:
        _print_results(results)

    # Return non-zero if any source reported an error.
    return 1 if any(result.errors for result in results) else 0


def _filter_items(
    items: Iterable[UpdateItem], since: datetime | None, max_items: int | None
) -> list[UpdateItem]:
    filtered: list[UpdateItem] = []
    for item in items:
        if since and item.published and item.published < since:
            continue
        filtered.append(item)
    if max_items:
        filtered.sort(key=lambda i: i.published or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        return filtered[:max_items]
    return filtered


def _results_to_json(results: Iterable[SourceResult]) -> str:
    payload = []
    for result in results:
        payload.append(
            {
                "source": result.source_name,
                "source_url": result.source_url,
                "items": [_item_to_dict(item) for item in result.items],
                "errors": result.errors,
            }
        )
    return json.dumps(payload, indent=2, default=_json_default)


def _item_to_dict(item: UpdateItem) -> dict:
    data = asdict(item)
    if item.published:
        data["published"] = item.published.isoformat()
    return data


def _json_default(value):
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"Type {type(value)!r} is not JSON serializable")


def _print_results(results: Iterable[SourceResult]) -> None:
    for result in results:
        header = f"=== {result.source_name} ==="
        print(header)
        if result.source_url:
            print(f"Source: {result.source_url}")
        if not result.items:
            print("No new items.")
        for item in result.items:
            print(f"- {item.title}")
            if item.published:
                print(f"  Published: {item.published.isoformat()}")
            if item.summary:
                print(f"  Summary: {item.summary}")
            if item.url:
                print(f"  Link: {item.url}")
        if result.errors:
            print("  Errors:")
            for error in result.errors:
                print(f"    - {error}")
        print()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
