# Morning Digest To-Do

Implementation checklist based on [Morning Digest Architecture](architecture.md).

## 1. User preference dashboard

- [x] Build the Next.js and React dashboard in `frontend/` using TypeScript.
- [x] Let users select topics, preferred sources, evidence level, and delivery time.
- [ ] Submit preferences to the API over HTTP as JSON and confirm when they are saved.

## 2. Preferences API and database

- [x] Define the preference payload with Pydantic and validate requests in FastAPI under `backend/api/`.
- [x] Add the Supabase migration for user preferences under `backend/supabase/migrations/`.
- [x] Save and retrieve each user's preferences in Supabase through `backend/database/`.

## 3. Scheduled execution

- [x] Create a Python entry point for manual runs in `backend/trigger/daily_digest.py`.
- [x] Retrieve and validate saved user preferences from Supabase at the start of each run.
- [ ] Choose Cron or Prefect and configure the daily morning workflow.
- [ ] Reconcile the Python scheduler with the `collect-news.ts`, `process-news.ts`, and `daily-digest.ts` entry points shown under `backend/trigger/` in the architecture.
- [ ] Set up the PydanticAI orchestrator and LLM integration in `backend/ai/`.
- [ ] Connect the orchestrator to the MCP server through an MCP client.
- [ ] Search for relevant news using the saved preferences and pass collected articles to the intelligence engine.

## 4. MCP server

- [ ] Build the Python FastMCP server in `backend/mcp_server/`.
- [ ] Implement `get_user_preferences` to retrieve saved preferences from Supabase.
- [ ] Implement `search_tech_news` to find recent articles using the user's topics and sources.
- [ ] Implement `search_research_papers` to find relevant papers and GitHub results.
- [ ] Implement `get_article_content` to retrieve content from article URLs.

## 5. External data sources

- [ ] Add RSS feed and news API collectors in `backend/collectors/`.
- [ ] Add a web search API integration for news discovery.
- [ ] Integrate research paper sources and GitHub for supporting evidence.
- [ ] Preserve original source URLs for cross-referencing and newsletter citations.

## 6. Python intelligence engine

- [ ] Extract article content with Trafilatura.
- [ ] Generate article embeddings with Sentence Transformers in `backend/embeddings/`.
- [ ] Use semantic similarity to deduplicate stories and retain independent sources for verification.
- [ ] Cross-reference claims across independent sources in `backend/verification/` and distinguish credible evidence from speculation or hype.
- [ ] Score and rank stories by credibility, relevance to the user's preferences, and significance in `backend/ranking/`.
- [ ] Select ranked stories for the newsletter using the user's evidence preferences.

## 7. Processed data storage

- [ ] Add Supabase PostgreSQL migrations for processed results and enable pgvector for embeddings.
- [ ] Store processed stories, embeddings, supporting sources, and ranking results.
- [ ] Make selected stories and their source URLs available to the newsletter generator.

## 8. Newsletter generation and delivery

- [ ] Generate personalized summaries of selected stories with citations linking to the original sources.
- [ ] Render the newsletter with a Jinja2 template in `backend/email/`.
- [ ] Send the newsletter through Resend at the user's preferred delivery time.
- [ ] Confirm the daily newsletter reaches the user's inbox.

## 9. Project setup and verification

- [ ] Set up `frontend/package.json` for the dashboard and document project setup in `README.md`.
- [ ] Add tests under `tests/` and configure `.github/workflows/` to run the project checks.
- [ ] Verify the full workflow from saving preferences through receiving the scheduled, personalized newsletter with source citations.
