"""Collect one shared batch before applying individual reader preferences."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import httpx

from api.schemas import PreferencesRequest
from collectors.articles import Article
from collectors.github import collect_github
from collectors.rss import collect_rss


def collect_news(client: httpx.Client, preferences: Sequence[PreferencesRequest], *,
                 now: datetime | None = None, max_age: timedelta = timedelta(days=1)) -> list[Article]:
    now = (now or datetime.now(UTC)).astimezone(UTC)
    sources = {source for pref in preferences for source in pref.sources}
    articles = collect_rss(client, sources, now=now, max_age=max_age)
    if "GitHub" in sources:
        topics = {topic for pref in preferences if "GitHub" in pref.sources for topic in pref.topics}
        articles.extend(collect_github(client, topics, now=now, max_age=max_age))
    return sorted(articles, key=lambda article: article.published_at, reverse=True)
