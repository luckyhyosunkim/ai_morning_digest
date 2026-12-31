import unittest
from datetime import UTC, datetime

import httpx

from api.schemas import PreferencesRequest
from collectors.articles import select_articles
from collectors.rss import FEEDS, collect_rss, parse_feed

NOW = datetime(2026, 12, 28, 12, tzinfo=UTC)
RSS = b"""<rss><channel><item>
<title>New chips</title><link>https://example.org/post?a=1&amp;b=2</link>
<description><![CDATA[<b>AI</b> &amp; compute]]></description>
<pubDate>Mon, 28 Dec 2026 11:00:00 +0100</pubDate>
</item></channel></rss>"""
ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
<title>Training</title><category term="Machine Learning"/>
<link rel="self" href="https://example.org/feed"/>
<link href="https://example.org/article"/>
<updated>2026-12-28T09:00:00Z</updated>
</entry></feed>"""


class CollectorTests(unittest.TestCase):
    def test_rss_normalization(self):
        article, = parse_feed(RSS, FEEDS[0])
        self.assertEqual(article.url, "https://example.org/post?a=1&b=2")
        self.assertEqual(article.summary, "AI & compute")
        self.assertEqual(article.published_at, NOW.replace(hour=10))
        self.assertIn("Semiconductors", article.topics)

    def test_atom_and_user_filters(self):
        atom, = parse_feed(ATOM, FEEDS[1])
        self.assertEqual(atom.url, "https://example.org/article")
        self.assertEqual(atom.topics, ("Machine Learning",))
        rss, = parse_feed(RSS, FEEDS[0])
        pref = PreferencesRequest(topics=["Artificial intelligence"], sources=["Tech publications"],
                                  evidence_level="balanced", delivery_time="08:00", timezone="UTC")
        self.assertEqual(select_articles([rss, rss, atom], pref), [rss])
        pref.sources = ["Hacker News"]
        self.assertEqual(select_articles([rss, atom], pref), [])
        pref.topics = ["Machine Learning"]
        self.assertEqual(select_articles([rss, atom], pref), [atom])

    def test_dates_and_invalid_items(self):
        for date in (b"26 Dec", b"29 Dec", b"invalid"):
            with self.subTest(date=date):
                data = RSS.replace(b"28 Dec", date)
                transport = httpx.MockTransport(lambda request: httpx.Response(200, content=data))
                with httpx.Client(transport=transport) as client:
                    self.assertEqual(collect_rss(client, ["Tech publications"], now=NOW), [])
        self.assertEqual(parse_feed(RSS.replace(b"https:", b"file:"), FEEDS[0]), [])

    def test_hacker_news(self):
        def respond(request):
            self.assertEqual(str(request.url), "https://news.ycombinator.com/rss")
            return httpx.Response(200, content=RSS)

        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            story, = collect_rss(client, ["Hacker News"], now=NOW)
        self.assertEqual(story.source, "Hacker News")
        self.assertEqual(story.url, "https://example.org/post?a=1&b=2")

    def test_fetch_once_and_continue_after_errors(self):
        for failure in (httpx.Response(503), httpx.Response(200, content=b"<broken")):
            calls = []

            def respond(request):
                calls.append(str(request.url))
                if str(request.url) == FEEDS[0].url:
                    return failure
                return httpx.Response(200, content=RSS)

            sources = ["Tech publications", "Hacker News"]
            with httpx.Client(transport=httpx.MockTransport(respond)) as client:
                with self.assertLogs("collectors.rss", level="WARNING"):
                    article, = collect_rss(client, sources * 2, now=NOW)
                self.assertEqual(collect_rss(client, ["GitHub"], now=NOW), [])
            self.assertEqual(article.source, "Hacker News")
            self.assertEqual(calls, [feed.url for feed in FEEDS if feed.category in sources])
