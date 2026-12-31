import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import UTC, datetime
from io import StringIO
from unittest.mock import patch

from api.schemas import PreferencesRequest
from collectors.articles import Article
from collectors.evidence import link_evidence
from collectors.rss import FEEDS, parse_feed
from trigger.daily_digest import main

NOW = datetime(2026, 12, 28, tzinfo=UTC)
PAPER = Article("Learning with Sparse Feedback", "https://arxiv.org/abs/2612.12345v2",
                "arXiv", "Research papers", NOW, "", ("Robotics",))
REPO = Article("lab/planner", "https://github.com/lab/planner", "GitHub", "GitHub", NOW,
               "The planner can recover from missing observations.", ("Robotics",))
RSS = b"""<rss><channel><item><title>Robotics results</title><link>https://example.org/post</link>
<description><![CDATA[The team used <a href="https://github.com/lab/planner">this toolkit.</a>
The results appear in arXiv:2612.12345. A new funding round is expected.]]></description>
<pubDate>Mon, 28 Dec 2026 00:00:00 +0000</pubDate></item></channel></rss>"""


class EvidenceTests(unittest.TestCase):
    def test_citations_stay_with_their_sentence(self):
        story, = parse_feed(RSS, FEEDS[0])
        repo_claim, paper_claim = link_evidence([story], [PAPER, REPO])[story.url]
        self.assertEqual(repo_claim.sources, (REPO,))
        self.assertEqual(repo_claim.claim, f"The team used this toolkit ({REPO.url}).")
        self.assertEqual(paper_claim.sources, (PAPER,))
        self.assertEqual(paper_claim.claim, "The results appear in arXiv:2612.12345.")

    def test_title_repository_name_and_repeated_statement(self):
        story, = parse_feed(RSS, FEEDS[0])
        story = replace(story, title="Learning with Sparse Feedback uses LAB/planner",
                        summary=REPO.summary)
        title, summary = link_evidence([story], [PAPER, REPO])[story.url]
        self.assertCountEqual(title.sources, (PAPER, REPO))
        self.assertEqual(summary.sources, (REPO,))

    def test_topic_overlap_and_similar_identifiers_do_not_match(self):
        story, = parse_feed(RSS, FEEDS[0])
        story = replace(story, summary="Robotics tests at lab/planner-plus cite arXiv:2612.12346.")
        self.assertEqual(link_evidence([story], [PAPER, REPO]), {})

    def test_collect_prints_only_reader_eligible_evidence(self):
        story, = parse_feed(RSS, FEEDS[0])
        reader = PreferencesRequest(topics=["Robotics"], sources=["Tech publications", "GitHub"],
                                    evidence_level="balanced", delivery_time="08:00", timezone="UTC")
        paper_reader = reader.model_copy(update={"sources": ["Research papers"]})
        output = StringIO()
        with patch("sys.argv", ["daily_digest", "--collect"]), redirect_stdout(output), \
                patch("trigger.daily_digest.load_digest_preferences", return_value=[reader, paper_reader]), \
                patch("trigger.daily_digest.collect_news", return_value=[story, REPO, PAPER]):
            main()
        self.assertIn(story.url, output.getvalue())
        self.assertIn(REPO.url, output.getvalue())
        self.assertNotIn(PAPER.url, output.getvalue())
