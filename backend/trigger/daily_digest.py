"""
Load preferences and optionally collect news with --collect. Use --cli for Supabase CLI login.

Run backend
$ uv run uvicorn api.main:app --reload

Run collect argparse
$ uv run python -m trigger.daily_digest --cli --collect
"""

import argparse
import subprocess
from collections import Counter

import httpx

from collectors.articles import select_articles
from collectors.evidence import link_evidence
from collectors.news import collect_news
from database.digest_preferences import load_digest_preferences


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", action="store_true",
                        help="Use the local Supabase CLI login.")
    parser.add_argument("--collect", action="store_true",
                        help="Collect news from users' selected sources.")
    args = parser.parse_args()
    try:
        preferences = load_digest_preferences(use_cli=args.cli)
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(
            "Supabase CLI query failed. Check installation, login and project access.") from exc
    except httpx.HTTPError as exc:
        raise SystemExit(
            "Could not retrieve preferences from the Supabase Data API.") from exc
    except (KeyError, ValueError, TypeError) as exc:
        raise SystemExit(
            "Supabase returned unexpected preference data.") from exc
    print(f"Saved preference records loaded and validated: {len(preferences)}")

    if args.collect:
        with httpx.Client(timeout=15) as client:
            articles = collect_news(client, preferences)
        matches = [select_articles(articles, pref) for pref in preferences]
        primary_sources = [article for article in articles
                           if article.category in {"Research papers", "GitHub"}]
        printed = set()
        for pref, items in zip(preferences, matches):
            candidates = select_articles(primary_sources, pref)
            for story_url, claims in link_evidence(items, candidates).items():
                for evidence in claims:
                    for source in evidence.sources:
                        citation = (story_url, evidence.claim, source.url)
                        if citation not in printed:
                            print(f"{story_url} — {evidence.claim}\n  {source.source}: {source.title} ({source.url})")
                            printed.add(citation)
        print(f"Recent entries: {len(articles)}")
        counts = Counter(article.source for article in articles)
        match_counts = Counter(
            article.source for items in matches for article in items)
        for name, count in sorted(counts.items()):
            print(
                f"  {name}: {count} recent entries, {match_counts[name]} matches across users")
        print(
            f"Users with matching articles: {sum(bool(items) for items in matches)}")
        print(f"Total article matches across users: {sum(map(len, matches))}")


if __name__ == "__main__":
    main()
