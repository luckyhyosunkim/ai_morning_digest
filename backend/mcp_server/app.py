"""
Usage: fastmcp call <server> <target>

Run the function get_user_preferences() :
$ uv run fastmcp call --command "python -m mcp_server.app" get_user_preferences
"""

import httpx
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from api.schemas import PreferencesRequest
from collectors.article_content import ArticleContentError, fetch_article_text
from collectors.articles import Article, select_articles
from collectors.news import collect_news
from collectors.rss import collect_rss
from database.digest_preferences import DigestPreferences, load_digest_preferences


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


@mcp.tool
def get_article_content(url: str) -> str:
    """Fetch readable article text from a public HTTP or HTTPS URL."""
    try:
        return fetch_article_text(url)
    except ArticleContentError as exc:
        raise ToolError(str(exc)) from exc


if __name__ == "__main__":
    mcp.run()
