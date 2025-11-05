"""Sources for immigration law updates."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
import json
from pathlib import Path
import re
from typing import Iterable, List
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from importlib import resources

from .models import SourceResult, UpdateItem

USER_AGENT = "ImmigrationUpdatesBot/1.0 (+https://example.com)"
DEFAULT_TIMEOUT = 15


class BaseSource(ABC):
    """Abstract base class for update sources."""

    name: str

    def __init__(self, name: str, info_url: str | None = None) -> None:
        self.name = name
        self.info_url = info_url

    def fetch(self) -> SourceResult:
        try:
            items = list(self._fetch_items())
            return SourceResult(self.name, self.info_url, items, [])
        except Exception as exc:  # pragma: no cover - defensive path
            return SourceResult(self.name, self.info_url, [], [f"{type(exc).__name__}: {exc}"])

    @abstractmethod
    def _fetch_items(self) -> Iterable[UpdateItem]:
        raise NotImplementedError


class RSSSource(BaseSource):
    """Fetches updates from an RSS or Atom feed."""

    def __init__(
        self,
        name: str,
        feed_url: str,
        summary_field: str | None = "description",
        info_url: str | None = None,
    ) -> None:
        super().__init__(name, info_url or feed_url)
        self.feed_url = feed_url
        self.summary_field = summary_field

    def _fetch_items(self) -> Iterable[UpdateItem]:
        yield from self._fetch_from_url(self.feed_url)

    def _fetch_from_url(self, feed_url: str) -> Iterable[UpdateItem]:
        request = Request(feed_url, headers={"User-Agent": USER_AGENT})
        try:
            with urlopen(request, timeout=DEFAULT_TIMEOUT) as response:
                content_type = response.headers.get("Content-Type", "application/xml")
                data = response.read()
        except HTTPError as exc:
            raise RuntimeError(f"HTTP error {exc.code} while fetching {feed_url}") from exc
        except URLError as exc:
            raise RuntimeError(f"Network error while fetching {feed_url}: {exc.reason}") from exc

        text = data.decode("utf-8", errors="ignore")
        # Try to parse as JSON feed first for modern endpoints.
        if "application/json" in content_type or text.strip().startswith("{"):
            yield from self._parse_json_feed(text)
        else:
            yield from self._parse_xml_feed(text, feed_url)

    def _parse_xml_feed(self, text: str, feed_url: str) -> Iterable[UpdateItem]:
        import xml.etree.ElementTree as ET

        try:
            root = ET.fromstring(text)
        except ET.ParseError as exc:  # pragma: no cover - defensive
            raise RuntimeError(f"Failed to parse XML feed from {feed_url}: {exc}") from exc
        channel = root.find("channel")
        if channel is None:
            entries = root.findall("{http://www.w3.org/2005/Atom}entry")
            if entries:
                for entry in entries:
                    title = _node_text(entry, "{http://www.w3.org/2005/Atom}title")
                    link = entry.find("{http://www.w3.org/2005/Atom}link")
                    href = link.get("href") if link is not None else ""
                    updated = _node_text(entry, "{http://www.w3.org/2005/Atom}updated")
                    summary = _node_text(entry, "{http://www.w3.org/2005/Atom}summary")
                    published = _parse_datetime(updated)
                    yield UpdateItem(self.name, title or "(no title)", href, published, _clean_summary(summary))
            return

        for item in channel.findall("item"):
            title = _node_text(item, "title") or "(no title)"
            link = _node_text(item, "link") or ""
            pub_date = _node_text(item, "pubDate")
            summary = _node_text(item, self.summary_field) if self.summary_field else None
            published = _parse_datetime(pub_date)
            yield UpdateItem(self.name, title, link, published, _clean_summary(summary))

    def _parse_json_feed(self, text: str) -> Iterable[UpdateItem]:
        data = json.loads(text)
        items: List[dict] = data.get("items", [])
        for item in items:
            title = item.get("title") or "(no title)"
            url = item.get("url") or item.get("external_url") or ""
            summary = item.get("summary") or item.get("content_text")
            published = None
            if "date_published" in item:
                published = _parse_datetime(item["date_published"])
            yield UpdateItem(self.name, title, url, published, _clean_summary(summary))


class LocalPDFListSource(BaseSource):
    """Reads precedent decisions from a newline-delimited list of PDF URLs."""

    def __init__(
        self,
        path: Path | str | None = None,
        name: str = "EOIR Precedent Decisions",
        info_url: str | None = "https://www.justice.gov/eoir/precedent-decisions",
    ) -> None:
        super().__init__(name, info_url)
        self.path = Path(path) if path is not None else None

    def _load_text(self) -> str:
        if self.path is not None:
            if not self.path.exists():
                raise FileNotFoundError(f"PDF list not found: {self.path}")
            return self.path.read_text(encoding="utf-8")

        data_dir = resources.files("immigration_updates").joinpath("data", "extracted_pdf_links.txt")
        if not data_dir.exists():
            raise FileNotFoundError("Bundled PDF list resource not found.")
        return data_dir.read_text(encoding="utf-8")

    def _fetch_items(self) -> Iterable[UpdateItem]:
        for raw_line in self._load_text().splitlines():
            url = raw_line.strip()
            if not url:
                continue
            parsed = urlparse(url)
            title = Path(parsed.path).name or url
            yield UpdateItem(self.name, title, url, None, None)


class RecentFederalRegisterSource(RSSSource):
    """Queries the Federal Register for immigration-related documents."""

    def __init__(self, search_term: str = "immigration") -> None:
        url = (
            "https://www.federalregister.gov/documents/search.rss?"
            "conditions%5Bpublication_date%5D%5Bgte%5D={start}&"
            "conditions%5Bterm%5D={term}"
        )
        start_date = (datetime.now(timezone.utc) - timedelta(days=90)).date().isoformat()
        feed_url = url.format(start=start_date, term=search_term)
        info_url = (
            "https://www.federalregister.gov/documents/search?"
            f"conditions%5Bpublication_date%5D%5Bgte%5D={start_date}&conditions%5Bterm%5D={search_term}"
        )
        super().__init__("Federal Register", feed_url, info_url=info_url)


class FallbackRSSSource(RSSSource):
    """RSS source that tries multiple feed URLs until one succeeds."""

    def __init__(
        self,
        name: str,
        feed_urls: list[str],
        summary_field: str | None = "description",
        info_url: str | None = None,
    ) -> None:
        if not feed_urls:
            raise ValueError("feed_urls must not be empty")
        self.feed_urls = feed_urls
        super().__init__(name, feed_urls[0], summary_field=summary_field, info_url=info_url)

    def _fetch_items(self) -> Iterable[UpdateItem]:
        errors: list[str] = []
        last_exc: Exception | None = None
        for url in self.feed_urls:
            try:
                for item in super()._fetch_from_url(url):
                    yield item
                # Update the active feed URL so future runs skip the failed options.
                self.feed_url = url
                return
            except Exception as exc:  # pragma: no cover - defensive
                errors.append(f"{url}: {exc}")
                last_exc = exc
        if last_exc:
            raise RuntimeError("; ".join(errors)) from last_exc


class USCISNewsSource(FallbackRSSSource):
    def __init__(self) -> None:
        super().__init__(
            "USCIS Newsroom",
            [
                "https://www.uscis.gov/newsroom/rss-feed/all-news",
                "https://www.uscis.gov/newsroom/rss-feed/AllNews",
            ],
            info_url="https://www.uscis.gov/newsroom",
        )


class EOIRPolicyMemosSource(FallbackRSSSource):
    def __init__(self) -> None:
        super().__init__(
            "EOIR Policy Updates",
            [
                "https://www.justice.gov/eoir/page/rss.xml?path=/eoir-operating-policies-and-procedures-memoranda",
                "https://www.justice.gov/eoir/page/rss.xml?path=policy-memos",
            ],
            info_url="https://www.justice.gov/eoir/policy-manual/volume-1/part-ii",
        )


DEFAULT_SOURCES: dict[str, BaseSource] = {
    "uscis": USCISNewsSource(),
    "eoir_policy": EOIRPolicyMemosSource(),
    "federal_register": RecentFederalRegisterSource(),
    "bia_precedent": LocalPDFListSource(),
}


def _node_text(parent, tag: str | None) -> str | None:
    if parent is None or tag is None:
        return None
    node = parent.find(tag)
    if node is None:
        return None
    return node.text


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    value = value.strip()
    # Some feeds return ISO 8601; fall back to RFC2822.
    iso_match = re.match(
        r"^(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})(?:[T ](?P<hour>\d{2}):(?P<minute>\d{2})(?::(?P<second>\d{2}))?(?P<tz>Z|[+-]\d{2}:?\d{2})?)?",
        value,
    )
    if iso_match:
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            pass
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (TypeError, ValueError):
        return None


def _clean_summary(summary: str | None) -> str | None:
    if summary is None:
        return None
    text = unescape(summary)
    # Remove basic HTML tags to keep output readable.
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", text).strip()

