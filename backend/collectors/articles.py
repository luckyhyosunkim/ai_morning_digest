"""Article format and preference matching shared by RSS and API collectors."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from api.schemas import PreferencesRequest, Source, Topic

KEYWORDS: dict[Topic, str] = {
    "Artificial intelligence": r"artificial intelligence|ai|llms?|openai|chatgpt|gpt|claude",
    "Machine Learning": r"machine learning|ml|deep learning|neural networks?|llms?",
    "Startups": r"startups?|venture capital|seed funding|series [a-z]",
    "Cybersecurity": r"cybersecurity|cyberattacks?|malware|ransomware|data breach|vulnerabilit(?:y|ies)",
    "Robotics": r"robots?|robotics|robotic|humanoids?",
    "Space": r"space|spacex|nasa|satellites?|rockets?",
    "Semiconductors": r"semiconductors?|chips?|gpus?|tsmc",
}


@dataclass(frozen=True)
class Article:
    title: str
    url: str
    source: str
    category: Source
    published_at: datetime
    summary: str
    topics: tuple[Topic, ...]


def match_topics(text: str) -> tuple[Topic, ...]:
    return tuple(topic for topic, pattern in KEYWORDS.items()
                 if re.search(rf"\b(?:{pattern})\b", text, re.I))


def select_articles(articles: Iterable[Article], preferences: PreferencesRequest) -> list[Article]:
    """Keep the newest matching entry for each original URL."""
    selected: dict[str, Article] = {}
    topics = set(preferences.topics)
    for article in articles:
        if article.category in preferences.sources and topics.intersection(article.topics):
            previous = selected.get(article.url)
            if previous is None or article.published_at > previous.published_at:
                selected[article.url] = article
    return sorted(selected.values(), key=lambda article: article.published_at, reverse=True)
