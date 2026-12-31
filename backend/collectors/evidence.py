"""Attach collected primary sources to the headline or sentence that cites them."""

import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import urlsplit

from collectors.articles import Article

URL = re.compile(r"https?://[^\s<>()\[\]\"']+", re.I)
PAPER_ID = r"(?:\d{4}\.\d{4,5}|[a-z][a-z.\-]+/\d{7})(?:v\d+)?"
ARXIV = re.compile(rf"\barxiv\s*:\s*({PAPER_ID})(?![\w.]*\w)", re.I)
REPOSITORY = re.compile(r"(?<![\w./-])([\w-]+/[\w.-]*[\w-])(?![\w/-])", re.I)


@dataclass(frozen=True)
class ClaimEvidence:
    claim: str
    sources: tuple[Article, ...]


def source_key(url: str) -> str | None:
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return None
    path = parts.path.strip("/")
    if host in {"github.com", "www.github.com"}:
        repo = re.match(r"([\w-]+/[\w.-]+)(?:/|$)", path)
        if repo:
            return "github:" + repo[1].lower().removesuffix(".git")
    if host in {"arxiv.org", "www.arxiv.org"}:
        paper = re.fullmatch(rf"(?:abs|pdf|html)/({PAPER_ID})(?:\.pdf)?", path, re.I)
        if paper:
            return "arxiv:" + paper[1].lower()
    return None


def sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", text)


def link_evidence(stories: Iterable[Article], candidates: Iterable[Article]) -> dict[str, list[ClaimEvidence]]:
    """Resolve explicit references in each selected news story against reader-eligible sources."""
    by_reference: dict[str, Article] = {}
    by_statement: dict[str, set[Article]] = defaultdict(set)
    papers_by_word: dict[str, list[tuple[str, Article]]] = defaultdict(list)
    for source in sorted(candidates, key=lambda item: item.published_at, reverse=True):
        if source.category not in {"Research papers", "GitHub"}:
            continue
        key = source_key(source.url)
        if not key or key in by_reference:
            continue
        by_reference[key] = source
        for statement in [source.title, *sentences(source.summary)]:
            words = re.findall(r"\w+", statement.casefold())
            if len(set(words)) >= 6:
                by_statement[statement.casefold().rstrip(".!?")].add(source)
        if source.category == "Research papers":
            # An unversioned reference may cite the latest collected announcement.
            by_reference.setdefault(re.sub(r"v\d+$", "", key), source)
            words = re.findall(r"\w+", source.title.casefold())
            if len(words) >= 3:
                papers_by_word[words[0]].append((" ".join(words), source))

    result = {}
    for story in stories:
        if story.category not in {"Tech publications", "Hacker News"}:
            continue
        linked = []
        for claim in dict.fromkeys([story.title, *sentences(story.summary)]):
            urls = URL.findall(claim)
            if claim == story.title:
                urls.append(story.url)
            references = [source_key(url.rstrip(".,;!?")) for url in urls]
            prose = URL.sub(" ", claim)
            references.extend("arxiv:" + match.lower() for match in ARXIV.findall(prose))
            references.extend("github:" + match.lower() for match in REPOSITORY.findall(prose))
            sources = {by_reference[key] for key in references if key in by_reference}
            words = re.findall(r"\w+", prose.casefold())
            sources.update(by_statement.get(claim.casefold().rstrip(".!?"), ()))
            normalized = " " + " ".join(words) + " "
            for word in set(words):
                for title, source in papers_by_word.get(word, ()):
                    if f" {title} " in normalized:
                        sources.add(source)
            if sources:
                linked.append(ClaimEvidence(claim, tuple(sorted(sources, key=lambda item: item.url))))
        if linked:
            result[story.url] = linked
    return result
