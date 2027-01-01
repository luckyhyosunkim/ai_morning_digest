"""
Usage: fastmcp call <server> <target>

Run the function get_user_preferences() :
$ uv run fastmcp call --command "python -m mcp_server.app" get_user_preferences
"""

from fastmcp import FastMCP
from database.digest_preferences import DigestPreferences, load_digest_preferences

import httpx
from api.schemas import PreferencesRequest
from collectors.articles import Article, select_articles
from collectors.rss import collect_rss

from collectors.news import collect_news


mcp = FastMCP("AI Morning Digest")


@mcp.tool
def get_user_preferences() -> list[DigestPreferences]:
    """Retrieve saved preferences for the daily digest."""
    return load_digest_preferences()


@mcp.tool
def search_tech_news(preferences: PreferencesRequest) -> list[Article]:
    """Find recent tech news matching one user's topics and sources."""
    sources = [
        source for source in preferences.sources
        if source in {"Tech publications", "Hacker News"}
    ]
    with httpx.Client(timeout=15) as client:
        articles = collect_rss(client, sources)

    return select_articles(articles, preferences)


@mcp.tool
def search_research_papers(preferences: PreferencesRequest) -> list[Article]:
    """Find recent papers and GitHub repositories matching one user's preferences."""
    sources = [
        source for source in preferences.sources
        if source in {"Research papers", "GitHub"}
    ]
    if not sources:
        return []

    research_preferences = preferences.model_copy(update={"sources": sources})
    with httpx.Client(timeout=15) as client:
        articles = collect_news(client, [research_preferences])

    return select_articles(articles, research_preferences)


if __name__ == "__main__":
    mcp.run()
