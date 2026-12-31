"""Find recently created public repositories for the requested GitHub topics."""

import logging
from datetime import UTC, datetime, timedelta

import httpx

from api.schemas import Topic
from collectors.articles import Article, match_topics

logger = logging.getLogger(__name__)

GITHUB_TOPICS: dict[Topic, str] = {
    "Artificial intelligence": "artificial-intelligence",
    "Machine Learning": "machine-learning",
    "Startups": "startup",
    "Cybersecurity": "cybersecurity",
    "Robotics": "robotics",
    "Space": "space",
    "Semiconductors": "semiconductor",
}


def parse_repository(repo: dict) -> Article:
    name = repo["full_name"]
    url = repo["html_url"]
    created = datetime.fromisoformat(repo["created_at"])
    if not isinstance(name, str) or url != f"https://github.com/{name}" or not created.tzinfo:
        raise ValueError("Invalid repository metadata")
    description = repo.get("description") or ""
    tags = " ".join(repo.get("topics") or [])
    topics = match_topics(f"{name} {description} {tags}".replace("-", " ").replace("_", " "))
    return Article(name, url, "GitHub", "GitHub", created.astimezone(UTC), description, topics)


def collect_github(client: httpx.Client, topics: set[Topic], *,
                   now: datetime, max_age: timedelta) -> list[Article]:
    since = now - max_age
    repositories: dict[str, Article] = {}
    for topic in sorted(topics):
        query = f"topic:{GITHUB_TOPICS[topic]} created:>={since.isoformat()} fork:false"
        try:
            response = client.get(
                "https://api.github.com/search/repositories",
                params={"q": query, "sort": "stars", "per_page": 30},
                headers={"Accept": "application/vnd.github+json", "User-Agent": "MorningDigest"},
            )
            response.raise_for_status()
            items = response.json()["items"]
            if not isinstance(items, list):
                raise ValueError("Invalid repository list")
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            logger.warning("GitHub search failed for %s: HTTP %s", topic, status)
            if status in (403, 429):
                break
            continue
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            logger.warning("GitHub search failed for %s: %s", topic, type(exc).__name__)
            continue

        for item in items:
            try:
                article = parse_repository(item)
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            if since <= article.published_at <= now:
                repositories[article.url] = article
    return list(repositories.values())
