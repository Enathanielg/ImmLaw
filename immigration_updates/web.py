"""Web interface for interacting with immigration law updates."""

from __future__ import annotations

import argparse
import atexit
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import html
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Lock, Thread
from typing import Iterable
from urllib.parse import parse_qs, urlparse

try:  # Optional dependency: Flask is only required for the richer UI.
    from flask import Flask, jsonify, redirect, request, url_for  # type: ignore
except ModuleNotFoundError:  # pragma: no cover - fallback path exercised in tests
    Flask = None  # type: ignore[assignment]

from .models import SourceResult, UpdateItem
from .sources import DEFAULT_SOURCES
from .state import DEFAULT_STATE_PATH, TrackerState

_REFETCH_INTERVAL = timedelta(hours=12)


class UpdateManager:
    """Coordinate fetching and caching update results for the web UI."""

    def __init__(
        self,
        state_path: Path = DEFAULT_STATE_PATH,
        interval: timedelta = _REFETCH_INTERVAL,
    ) -> None:
        self.state_path = Path(state_path)
        self.interval = interval
        self._state = TrackerState.load(self.state_path)
        self._results: list[SourceResult] = []
        self._last_refreshed: datetime | None = None
        self._lock = Lock()
        self._stop = Event()
        self._thread: Thread | None = None

    def start(self) -> None:
        """Start the background refresh loop if it is not already running."""

        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Request the background loop to terminate."""

        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1)

    def refresh(self) -> list[SourceResult]:
        """Fetch the latest updates from all sources and cache the results."""

        with self._lock:
            results: list[SourceResult] = []
            for source in DEFAULT_SOURCES.values():
                result = source.fetch()
                new_items = self._state.filter_new_items(result.items)
                results.append(
                    SourceResult(result.source_name, result.source_url, new_items, result.errors)
                )
            if results:
                self._state.save(self.state_path)
            self._results = results
            self._last_refreshed = datetime.now(timezone.utc)
            return [
                SourceResult(r.source_name, r.source_url, list(r.items), list(r.errors))
                for r in self._results
            ]

    def get_results(self) -> tuple[list[SourceResult], datetime | None]:
        """Return the cached results and timestamp of the last refresh."""

        with self._lock:
            return (
                [
                    SourceResult(r.source_name, r.source_url, list(r.items), list(r.errors))
                    for r in self._results
                ],
                self._last_refreshed,
            )

    def _run_loop(self) -> None:
        """Background loop that refreshes data on a fixed cadence."""

        while not self._stop.is_set():
            try:
                self.refresh()
            except Exception:  # pragma: no cover - defensive path
                # Errors are captured within each SourceResult; the loop should continue.
                pass
            if self._stop.wait(self.interval.total_seconds()):
                break


def _format_datetime(dt: datetime | None) -> str:
    return dt.isoformat() if dt else ""


def _item_to_dict(item: UpdateItem) -> dict:
    data = asdict(item)
    if item.published:
        data["published"] = item.published.isoformat()
    return data


def _json_default(value):
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"Type {type(value)!r} is not JSON serializable")


def _render_dashboard_html(
    results: Iterable[SourceResult],
    last_refreshed: datetime | None,
    status: str | None,
    interval_hours: int,
) -> str:
    """Render a lightweight HTML dashboard without relying on Flask templates."""

    parts: list[str] = [
        "<!doctype html>",
        '<html lang="en">',
        "  <head>",
        '    <meta charset="utf-8">',
        "    <title>Immigration Law Updates</title>",
        '    <meta name="viewport" content="width=device-width, initial-scale=1">',
        "    <style>",
        "      body {",
        "        font-family: system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;",
        "        margin: 0;",
        "        padding: 0;",
        "        background: #f6f7fb;",
        "        color: #0f172a;",
        "      }",
        "      header {",
        "        background: #1d4ed8;",
        "        color: white;",
        "        padding: 1.5rem;",
        "      }",
        "      main {",
        "        max-width: 960px;",
        "        margin: 2rem auto;",
        "        padding: 0 1rem 3rem;",
        "      }",
        "      h1 {",
        "        margin: 0 0 0.5rem;",
        "        font-size: 2rem;",
        "      }",
        "      p.subtitle {",
        "        margin: 0;",
        "        opacity: 0.85;",
        "      }",
        "      .actions {",
        "        margin: 1.5rem 0;",
        "        display: flex;",
        "        flex-wrap: wrap;",
        "        gap: 1rem;",
        "        align-items: center;",
        "      }",
        "      button {",
        "        background: #1d4ed8;",
        "        border: none;",
        "        color: white;",
        "        padding: 0.75rem 1.25rem;",
        "        border-radius: 0.5rem;",
        "        font-size: 1rem;",
        "        cursor: pointer;",
        "        transition: background 0.2s ease-in-out;",
        "      }",
        "      button:hover {",
        "        background: #2563eb;",
        "      }",
        "      .status {",
        "        padding: 0.75rem 1rem;",
        "        border-radius: 0.5rem;",
        "        background: #dbeafe;",
        "        color: #1e3a8a;",
        "      }",
        "      .source {",
        "        background: white;",
        "        border-radius: 0.75rem;",
        "        box-shadow: 0 12px 24px rgba(15, 23, 42, 0.08);",
        "        margin-bottom: 1.5rem;",
        "        padding: 1.25rem 1.5rem;",
        "      }",
        "      .source h2 {",
        "        margin-top: 0;",
        "        margin-bottom: 0.5rem;",
        "        font-size: 1.25rem;",
        "      }",
        "      .source .source-link {",
        "        display: inline-block;",
        "        margin-bottom: 0.75rem;",
        "        font-size: 0.95rem;",
        "        color: #1d4ed8;",
        "        text-decoration: none;",
        "      }",
        "      .source .source-link:hover {",
        "        text-decoration: underline;",
        "      }",
        "      .source time {",
        "        display: block;",
        "        font-size: 0.9rem;",
        "        color: #475569;",
        "        margin-bottom: 0.75rem;",
        "      }",
        "      .item {",
        "        border-top: 1px solid #e2e8f0;",
        "        padding: 0.75rem 0;",
        "      }",
        "      .item:first-of-type {",
        "        border-top: none;",
        "      }",
        "      .item h3 {",
        "        margin: 0;",
        "        font-size: 1.05rem;",
        "      }",
        "      .item h3 a {",
        "        color: inherit;",
        "        text-decoration: none;",
        "      }",
        "      .item h3 a:hover {",
        "        text-decoration: underline;",
        "      }",
        "      .item time {",
        "        display: block;",
        "        font-size: 0.85rem;",
        "        color: #64748b;",
        "        margin: 0.25rem 0;",
        "      }",
        "      .item p {",
        "        margin: 0.25rem 0 0;",
        "        color: #475569;",
        "      }",
        "      .empty-state {",
        "        text-align: center;",
        "        padding: 3rem 1rem;",
        "        color: #64748b;",
        "      }",
        "      footer {",
        "        text-align: center;",
        "        font-size: 0.85rem;",
        "        color: #64748b;",
        "        margin-top: 3rem;",
        "      }",
        "      @media (max-width: 600px) {",
        "        header, main {",
        "          padding-left: 1.25rem;",
        "          padding-right: 1.25rem;",
        "        }",
        "      }",
        "    </style>",
        "  </head>",
        "  <body>",
        "    <header>",
        "      <h1>Immigration Law Updates</h1>",
        "      <p class=\"subtitle\">Monitor USCIS, EOIR, Federal Register, and precedent releases in one place.</p>",
        "    </header>",
        "    <main>",
        "      <section class=\"actions\">",
        "        <form method=\"post\" action=\"/refresh\">",
        "          <button type=\"submit\">Fetch Latest Updates</button>",
        "        </form>",
        "        <div>",
        f"          <p>Updates run automatically every {interval_hours} hours.</p>",
    ]

    if last_refreshed:
        parts.append(
            f"          <p class=\"status\">Last refreshed {html.escape(last_refreshed.isoformat())}</p>"
        )
    else:
        parts.append(
            "          <p class=\"status\">Waiting for the first refresh&mdash;press the button to get started.</p>"
        )

    parts.append("        </div>")
    parts.append("      </section>")

    if status == "refreshed":
        parts.append("      <div class=\"status\">Fetched the most recent updates.</div>")

    rendered_any = False
    for result in results:
        rendered_any = True
        parts.append("      <article class=\"source\">")
        parts.append(f"        <h2>{html.escape(result.source_name)}</h2>")
        if result.source_url:
            parts.append(
                f"        <a class=\"source-link\" href=\"{html.escape(result.source_url)}\" target=\"_blank\" rel=\"noopener\">View official source</a>"
            )
        if result.items:
            item_count = len(result.items)
            plural = "s" if item_count != 1 else ""
            parts.append(
                f"        <time>Showing {item_count} new item{plural}.</time>"
            )
            for item in result.items:
                parts.append("        <div class=\"item\">")
                title = html.escape(item.title)
                if item.url:
                    parts.append(
                        f"          <h3><a href=\"{html.escape(item.url)}\" target=\"_blank\" rel=\"noopener\">{title}</a></h3>"
                    )
                else:
                    parts.append(f"          <h3>{title}</h3>")
                if item.published:
                    parts.append(
                        f"          <time datetime=\"{item.published.isoformat()}\">Published {html.escape(item.published.isoformat())}</time>"
                    )
                if item.summary:
                    parts.append(f"          <p>{html.escape(item.summary)}</p>")
                parts.append("        </div>")
        else:
            parts.append("        <time>No new items were found in the latest run.</time>")

        if result.errors:
            parts.append(
                "        <div class=\"status\" style=\"margin-top: 0.75rem; background: #fee2e2; color: #991b1b;\">"
            )
            parts.append("          <strong>Errors:</strong>")
            parts.append("          <ul>")
            for error in result.errors:
                parts.append(f"            <li>{html.escape(error)}</li>")
            parts.append("          </ul>")
            parts.append("        </div>")

        parts.append("      </article>")

    if not rendered_any:
        parts.append("      <div class=\"empty-state\">")
        parts.append("        <p>No results yet. Start a manual refresh to populate the dashboard.</p>")
        parts.append("      </div>")

    parts.extend(
        [
            "      <footer>",
            "        <p>Data is pulled from publicly available government sources. Entries already seen are hidden automatically.</p>",
            "      </footer>",
            "    </main>",
            "  </body>",
            "</html>",
        ]
    )

    return "\n".join(parts)


if Flask:  # pragma: no cover - exercised when Flask is available

    def create_app() -> Flask:
        """Create a configured Flask application for serving the web UI."""

        app = Flask(__name__)
        manager = UpdateManager()
        manager.start()
        atexit.register(manager.stop)

        @app.get("/")
        def index():
            results, last_refreshed = manager.get_results()
            status = request.args.get("status")
            html_body = _render_dashboard_html(
                results,
                last_refreshed,
                status,
                int(manager.interval.total_seconds() // 3600),
            )
            return html_body, HTTPStatus.OK, {"Content-Type": "text/html; charset=utf-8"}

        @app.post("/refresh")
        def refresh():
            manager.refresh()
            return redirect(url_for("index", status="refreshed"))

        @app.get("/api/updates")
        def updates_api():
            results, last_refreshed = manager.get_results()
            payload = {
                "last_refreshed": _format_datetime(last_refreshed),
                "interval_hours": int(manager.interval.total_seconds() // 3600),
                "sources": [
                    {
                        "source": result.source_name,
                        "source_url": result.source_url,
                        "items": [_item_to_dict(item) for item in result.items],
                        "errors": result.errors,
                    }
                    for result in results
                ],
            }
            return jsonify(payload)

        return app

else:

    create_app = None  # type: ignore[assignment]


def serve(host: str = "0.0.0.0", port: int = 8000) -> None:
    """Run a minimal HTTP server that serves the dashboard without Flask."""

    manager = UpdateManager()
    manager.start()

    handler = _build_handler(manager)
    with ThreadingHTTPServer((host, port), handler) as httpd:
        httpd.timeout = 1
        print(f"Serving immigration updates dashboard on http://{host}:{port}")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopping dashboard server...")
        finally:
            manager.stop()


def _build_handler(manager: UpdateManager):
    class DashboardHandler(BaseHTTPRequestHandler):
        _manager = manager

        def do_GET(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
            parsed = urlparse(self.path)
            if parsed.path == "/":
                status = parse_qs(parsed.query).get("status", [None])[0]
                results, last_refreshed = self._manager.get_results()
                html_body = _render_dashboard_html(
                    results,
                    last_refreshed,
                    status,
                    int(self._manager.interval.total_seconds() // 3600),
                )
                data = html_body.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return

            if parsed.path == "/api/updates":
                results, last_refreshed = self._manager.get_results()
                payload = {
                    "last_refreshed": _format_datetime(last_refreshed),
                    "interval_hours": int(self._manager.interval.total_seconds() // 3600),
                    "sources": [
                        {
                            "source": result.source_name,
                            "source_url": result.source_url,
                            "items": [_item_to_dict(item) for item in result.items],
                            "errors": result.errors,
                        }
                        for result in results
                    ],
                }
                data = json.dumps(payload, indent=2, default=_json_default).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return

            self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
            parsed = urlparse(self.path)
            if parsed.path == "/refresh":
                self._manager.refresh()
                self.send_response(HTTPStatus.SEE_OTHER)
                self.send_header("Location", "/?status=refreshed")
                self.end_headers()
                return

            self.send_error(HTTPStatus.NOT_FOUND)

        def log_message(self, format: str, *args) -> None:  # noqa: A003 - signature required
            # Mirror the default logging format but allow tests to silence output if needed.
            print("%s - - [%s] %s" % (self.client_address[0], self.log_date_time_string(), format % args))

    return DashboardHandler


def main(argv: Iterable[str] | None = None) -> int:
    """Entry point used by ``python -m immigration_updates.web``."""

    parser = argparse.ArgumentParser(description="Serve the immigration updates dashboard.")
    parser.add_argument("--host", default="0.0.0.0", help="Hostname or IP address to bind (default: %(default)s)")
    parser.add_argument("--port", type=int, default=5000 if Flask else 8000, help="Port to bind (default: %(default)s)")
    parser.add_argument(
        "--no-browser", action="store_true", help="Ignored for compatibility with Flask's CLI options."
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if Flask:
        app = create_app()
        app.run(debug=True, host=args.host, port=args.port)
    else:
        serve(args.host, args.port)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
