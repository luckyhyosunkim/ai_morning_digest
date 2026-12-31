"""Fetch a shared batch of RSS 2.0 and Atom stories for a digest run."""

import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

import httpx

from api.schemas import Source
from collectors.articles import Article, match_topics
from collectors.evidence import source_key

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Feed:
    name: str
    category: Source
    url: str


FEEDS = (
    Feed("TechCrunch", "Tech publications", "https://techcrunch.com/feed/"),
    Feed("Hacker News", "Hacker News", "https://news.ycombinator.com/rss"),
    Feed("arXiv", "Research papers", "https://rss.arxiv.org/atom/cs"),
)


def plain_text(value: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", value)).split())


class SummaryParser(HTMLParser):
    """Keep inline primary-source links adjacent to the text that cites them."""

    def __init__(self):
        super().__init__()
        self.parts = []
        self.href = None

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href") or ""
            self.href = href if href.startswith(("https://", "http://")) and source_key(href) else None
        elif tag in {"br", "p", "div", "li"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            # Keep a sentence-ending anchor and its URL in the same sentence.
            tail = self.parts[-1] if self.parts else ""
            if tail and tail[-1] in ".!?":
                self.parts[-1] = tail[:-1]
                self.parts.append(f" ({self.href}){tail[-1]}")
            else:
                self.parts.append(f" ({self.href})")
            self.href = None
        elif tag in {"p", "div", "li"}:
            self.parts.append(" ")


def summary_text(value: str) -> str:
    parser = SummaryParser()
    try:
        parser.feed(value)
        parser.close()
    except (ValueError, AssertionError):
        return plain_text(value)
    return " ".join("".join(parser.parts).split())


def parse_feed(data: bytes, feed: Feed) -> list[Article]:
    root = ET.fromstring(data)
    atom = root.tag == "{http://www.w3.org/2005/Atom}feed"
    if not atom and root.find("channel") is None:
        raise ValueError("Expected RSS or Atom")
    articles = []
    for item in root.findall("{*}entry" if atom else "channel/item"):
        title = plain_text(item.findtext("{*}title", ""))
        if atom:
            url = next((link.get("href", "") for link in item.findall("{*}link")
                        if link.get("rel", "alternate") == "alternate"), "")
            date = item.findtext("{*}published") or item.findtext("{*}updated")
            description = item.findtext("{*}summary") or item.findtext("{*}content")
        else:
            url = item.findtext("link", "")
            date = item.findtext("pubDate")
            description = item.findtext("description")
        summary = summary_text(description or "")
        url = url.strip()
        if not title or not date:
            continue
        try:
            parts = urlsplit(url)
            if parts.scheme not in {"http", "https"} or not parts.hostname:
                continue
            published = datetime.fromisoformat(date) if atom else parsedate_to_datetime(date)
            published = published.replace(tzinfo=published.tzinfo or UTC).astimezone(UTC)
        except (ValueError, OverflowError):
            continue
        tags = " ".join(tag.get("term") or tag.text or "" for tag in item.findall("{*}category"))
        topics = match_topics(f"{title} {summary} {tags}")
        articles.append(Article(title, url, feed.name, feed.category, published, summary, topics))
    return articles


def collect_rss(client: httpx.Client, sources: Iterable[Source], *,
                now: datetime | None = None, max_age: timedelta = timedelta(days=1)) -> list[Article]:
    """Fetch each requested feed once, skipping failed feeds and undated items."""
    now = now or datetime.now(UTC)
    articles = []
    selected = set(sources)
    for feed in FEEDS:
        if feed.category not in selected:
            continue
        try:
            headers = {"User-Agent": "MorningDigest/0.1 (RSS reader)"}
            with client.stream("GET", feed.url, headers=headers, follow_redirects=True) as response:
                response.raise_for_status()
                data = bytearray()
                for chunk in response.iter_bytes(chunk_size=65536):
                    data.extend(chunk)
                    if len(data) > 5_000_000:
                        raise ValueError("Feed exceeds 5 MB")
            entries = parse_feed(bytes(data), feed)
        except httpx.HTTPStatusError as exc:
            logger.warning("Skipping %s feed: HTTP %s", feed.name, exc.response.status_code)
            continue
        except (httpx.HTTPError, httpx.InvalidURL, ET.ParseError, ValueError, LookupError) as exc:
            logger.warning("Skipping %s feed: %s", feed.name, type(exc).__name__)
            continue
        articles.extend(a for a in entries if now - max_age <= a.published_at <= now)
    return articles
