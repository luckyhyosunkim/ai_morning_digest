# ai_morning_digest

### Run the project

frontend: `npm run dev`

backend: `uv run uvicorn api.main:app --reload`

### News sources

Apply the Supabase migrations in order before deploying the updated app.
The December 28 migration changes the table constraint to allow Social media
and Hacker News. It is needed even when the preferences table is empty.
If any rows still use Company blogs or Independent writers, resolve those
selections before applying the migration. It does not rewrite user data.

Run the following commands from `backend/`. Add `--cli` to use your local Supabase CLI login.

| Command | What runs |
| --- | --- |
| `uv run python -m trigger.daily_digest` | Load and validate saved preferences |
| `uv run python -m trigger.daily_digest --rss` | Retrieve selected TechCrunch and Hacker News feeds |
| `uv run python -m trigger.daily_digest --collect` | Retrieve selected feeds and configured social APIs |
| `uv run python -m unittest discover -s tests -v` | Test collectors and preference handling offline |

The runner fetches one shared batch, keeps entries from the last 24 hours,
then filters by each user's sources and topics. It prints counts by provider.
The **Social media** choice enables both API collectors in `--collect` mode.
Each provider can run independently. A missing credential, rejected request
or rate limit skips that provider for the run.

### Optional API access

Set only the credentials you have in `backend/.env`. Keep them out of Git.

```dotenv
REDDIT_CLIENT_ID=
REDDIT_CLIENT_SECRET=
REDDIT_USER_AGENT=
REDDIT_SUBREDDIT=technology
X_BEARER_TOKEN=
```

- **Reddit** requires an approved confidential client with [app-only OAuth access](https://github.com/reddit-archive/reddit/wiki/oauth2#application-only-oauth).
  Use a [descriptive user agent](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki)
  such as `server:morning-digest:0.1 (by /u/YOUR_USERNAME)`.
  Supply a single subreddit name without `r/`. The collector requests up to
  100 new submissions and links to each discussion. Reddit is
  [retiring public Data API access](https://support.reddithelp.com/hc/en-us/articles/54353370049684-Changelog-October-8-2026).
  This collector is for existing authorized clients while their access is available.
- **X** requires a bearer token with [recent search access](https://docs.x.com/x-api/posts/search-posts-recent).
  One request searches the combined topic names of users who selected Social media,
  excludes reposts, and asks for up to 10 posts. [X charges for API usage](https://docs.x.com/x-api/getting-started/pricing).
  Check your spending limit before enabling it.

These are single-page samples. Busy sources may have more posts than the runner retrieves.
