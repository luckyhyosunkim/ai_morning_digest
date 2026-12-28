"""
$ cd backend

# Use Supabase CLI
$ $ uv run python -m trigger.daily_digest --cli

# RSS only
$ uv run python -m trigger.daily_digest --rss --cli

# All configured sources
$uv run python -m trigger.daily_digest --collect --cli
"""

import argparse
import subprocess
from collections import Counter

import httpx

from collectors.articles import select_articles
from collectors.news import collect_news
from database.digest_preferences import load_digest_preferences


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", action="store_true",
                        help="Use the local Supabase CLI login.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rss", action="store_true",
                      help="Collect selected RSS feeds only (TechCrunch and Hacker News).")
    mode.add_argument("--collect", action="store_true",
                      help="Collect selected RSS feeds and configured Reddit and X APIs.")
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

    if args.rss or args.collect:
        with httpx.Client(timeout=15) as client:
            articles = collect_news(
                client, preferences, include_social=args.collect)
        matches = [select_articles(articles, pref) for pref in preferences]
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


# Every Python module has a special variable called __name__.
# When you execute your file as the starting module: $ python -m trigger.daily_digest
# Then Python sets: __name__ == "__main__"
# Therefore, if __name__ == "__main__" is True.
# This prevents your daily digest from accidentally starting whenever another file imports it.
if __name__ == "__main__":
    main()
