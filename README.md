# ai_morning_digest

### Run the project

frontend: `npm run dev`

backend: `uv run uvicorn api.main:app --reload`

### News sources

Apply the Supabase migrations in order before deploying the updated app.
The December 29 migration removes the retired source from mixed selections
and keeps the other sources in their original order. If it is the only source
for any user, choose a replacement with that user before applying the migration.

Run the following commands from `backend/`. Add `--cli` to use your local Supabase CLI login.

| Command | What runs |
| --- | --- |
| `uv run python -m trigger.daily_digest` | Load and validate saved preferences |
| `uv run python -m trigger.daily_digest --collect` | Fetch selected sources and print claim citations and per-provider match counts |
| `uv run python -m unittest discover -s tests -v` | Test collectors and preference handling offline |

The runner shares one batch across readers, keeps entries from the last 24 hours,
then selects the newest matching entry per URL for each reader.

| Preference | Coverage |
| --- | --- |
| Tech publications | TechCrunch RSS |
| Hacker News | Hacker News RSS |
| Research papers | arXiv computer science Atom announcements, including updates |
| GitHub | Up to 30 newly created public non-fork repositories per selected GitHub topic, sorted by stars |

GitHub search uses one public request per distinct topic selected by GitHub readers.
A rate limit can leave the batch incomplete. The runner logs failures and keeps
other results. The runner links a headline or summary sentence to a selected paper or repository
when it cites the source URL, arXiv identifier, full repository name, or a paper
title of at least three words. It also matches a statement repeated in the source
metadata when it contains at least six distinct words. The output includes the
story URL, claim text, and primary source URL for later verification.
