import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import httpx

from api.schemas import PreferencesRequest
from collectors.articles import Article, select_articles
from collectors.news import collect_news

NOW = datetime(2026, 12, 28, 12, tzinfo=UTC)
REPO = {
    "full_name": "org/model",
    "html_url": "https://github.com/org/model",
    "description": None,
    "topics": ["machine-learning", "robotics"],
    "created_at": "2026-12-28T11:00:00Z",
}
PAPER = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
<title>Robotics and planning</title><link href="https://arxiv.org/abs/1234.56789"/>
<published>2026-12-28T00:00:00-05:00</published></entry></feed>"""


def reader(source, topic):
    return PreferencesRequest(sources=[source], topics=[topic], evidence_level="balanced",
                              delivery_time="08:00", timezone="UTC")


class NewsTests(unittest.TestCase):
    def test_shared_batch_and_reader_isolation(self):
        calls = []

        def respond(request):
            calls.append(request.url.host)
            if request.url.host == "rss.arxiv.org":
                return httpx.Response(200, content=PAPER)
            self.assertIn("topic:machine-learning ", request.url.params["q"])
            self.assertIn("created:>=", request.url.params["q"])
            return httpx.Response(200, json={"items": [
                {}, REPO, REPO, dict(REPO, created_at="2026-12-27T11:00:00Z",
                                     html_url="https://github.com/org/old", full_name="org/old"),
            ]})

        github = reader("GitHub", "Machine Learning")
        papers = reader("Research papers", "Robotics")
        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            self.assertEqual(collect_news(client, [], now=NOW), [])
            repo, paper = collect_news(client, [github, papers, github, papers], now=NOW)
        self.assertCountEqual(calls, ["rss.arxiv.org", "api.github.com"])
        self.assertEqual(repo.url, REPO["html_url"])
        self.assertEqual(paper.source, "arXiv")
        self.assertEqual(select_articles([repo, paper], github), [repo])
        self.assertEqual(select_articles([repo, paper], papers), [paper])

    def test_rate_limit_preserves_other_sources(self):
        def respond(request):
            if request.url.host == "api.github.com":
                return httpx.Response(429)
            return httpx.Response(200, content=PAPER)

        readers = [reader("GitHub", "Robotics"), reader("Research papers", "Robotics")]
        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            with self.assertLogs("collectors.github", level="WARNING"):
                paper, = collect_news(client, readers, now=NOW)
        self.assertEqual(paper.source, "arXiv")

    def test_newest_matching_url_wins_even_when_unsorted(self):
        article = Article("New", "https://example.org", "Hacker News", "Hacker News",
                          NOW, "", ("Robotics",))
        old = replace(article, published_at=NOW - timedelta(hours=1))
        pref = reader("Hacker News", "Robotics")
        self.assertEqual(select_articles([old, article], pref), [article])
