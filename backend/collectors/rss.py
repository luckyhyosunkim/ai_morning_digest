"""Fetch a shared batch of RSS 2.0 and Atom stories for a digest run."""

import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

import httpx

from api.schemas import Source
from collectors.articles import Article, match_topics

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
        summary = plain_text(description or "")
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
