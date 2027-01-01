# Morning Digest Architecture

## Purpose

This project is AI-powered, evidence-based tech intelligence system, rather than just an automated news aggregator. The core product is a personalized, evidence-based tech newsletter, and the dashboard is simply the interface for controlling what the system delivers.

The system should be able to:

- Collect the latest technology news every day.
- Distinguish credible information from speculation and hype.
- Cross-reference information across independent sources.
- Detect duplicate stories using semantic similarity.
- Rank news by credibility, relevance and significance.
- Generate summaries with original source citations.
- Deliver a personalized daily newsletter via email.

## Fundamental Flow

When a user saves preferences, the dashboard sends them to FastAPI, which writes them to Supabase. During the daily run, the orchestrator uses a Model Context Protocol (MCP) client to call tools in `backend/mcp_server/`. Those tools read the saved preferences and fetch source material for the intelligence engine.

```mermaid
flowchart TD
    A["User selects topics"]
    B[("Save preferences in Supabase")]
    C["Daily Scheduler"]
    D["AI Orchestrator"]
    E["Retrieve preferences via MCP"]
    F["Search news based on preferences"]
    G["Python Intelligence Engine"]
    H["Evidence Verification & Ranking"]
    I["Generate Personalized Newsletter"]
    J["Deliver Email"]

    A --> B
    C --> D --> E
    B --> E
    E --> F --> G --> H --> I --> J
```

## High-Level Architecture

```mermaid
flowchart TD
    subgraph L1["1. User Preference Management — TypeScript"]
        USER["User"]
        UI["Preference Dashboard<br/>Next.js + React"]
        TOPICS["Select Topics, Sources,<br/>Evidence Level & Delivery Time"]

        USER --> UI --> TOPICS
    end

    subgraph L2["2. API & Database"]
        API["FastAPI + Pydantic"]
        DB[("Supabase<br/>User Preferences")]

        API -->|Save Preferences| DB
    end

    subgraph L3["3. Scheduled Execution — Python"]
        CRON["Daily Scheduler<br/>Cron / Prefect"]
        AGENT["AI Orchestrator<br/>PydanticAI + LLM"]
        CLIENT["MCP Client"]

        CRON -->|Every Morning| AGENT
        AGENT <--> CLIENT
    end

    subgraph L4["4. MCP Server — Python"]
        SERVER["Custom MCP Server<br/>FastMCP"]
        PREF["get_user_preferences"]
        NEWS["search_tech_news"]
        RESEARCH["search_research_papers"]
        ARTICLE["get_article_content"]

        SERVER --> PREF
        SERVER --> NEWS
        SERVER --> RESEARCH
        SERVER --> ARTICLE
    end

    subgraph L5["5. External Data Sources"]
        RSS["TechCrunch and Hacker News RSS feeds"]
        WEB["Web Search APIs"]
        PAPERS["arXiv Atom feed and GitHub repository search API"]
    end

    subgraph L6["6. Intelligence Engine — Python"]
        EXTRACT["Article Extraction<br/>Trafilatura"]
        EMBED["Embedding Generation<br/>Sentence Transformers"]
        DEDUP["Semantic Deduplication"]
        VERIFY["Evidence Verification"]
        RANK["Credibility & Relevance Ranking"]

        EXTRACT --> EMBED --> DEDUP --> VERIFY --> RANK
    end

    subgraph L7["7. Processed Data Storage"]
        STORE[("Supabase<br/>PostgreSQL + pgvector")]
    end

    subgraph L8["8. Newsletter Delivery — Python"]
        SUMMARY["AI Summarization"]
        TEMPLATE["Email Template<br/>Jinja2"]
        EMAIL["Email Delivery<br/>Resend"]
        INBOX["User Inbox"]

        SUMMARY --> TEMPLATE --> EMAIL --> INBOX
    end

    TOPICS -->|HTTP / JSON| API
    DB -.->|Saved Preferences| PREF
    CLIENT <--> SERVER

    NEWS <--> RSS
    NEWS <--> WEB
    RESEARCH <--> PAPERS
    ARTICLE <--> WEB

    AGENT -->|Retrieved Articles| EXTRACT
    RANK --> STORE
    STORE --> SUMMARY

    classDef ts fill:#dbeafe,stroke:#2563eb,color:#1e40af
    classDef py fill:#fef3c7,stroke:#d97706,color:#92400e
    classDef mcp fill:#ede9fe,stroke:#7c3aed,color:#5b21b6
    classDef db fill:#d1fae5,stroke:#059669,color:#065f46
    classDef external fill:#f1f5f9,stroke:#64748b,color:#334155

    class UI,TOPICS ts
    class API,CRON,AGENT,EXTRACT,EMBED,DEDUP,VERIFY,RANK,SUMMARY,TEMPLATE py
    class CLIENT,SERVER,PREF,NEWS,RESEARCH,ARTICLE mcp
    class DB,STORE db
    class USER,RSS,WEB,PAPERS,EMAIL,INBOX external
```

## News and Research Collection

Each MCP search receives one user's preferences. `search_tech_news()` calls `collect_rss()` directly for the selected tech news feeds. `search_research_papers()` passes only the selected research sources to `collect_news()`, which calls `collect_rss()` for arXiv and adds `collect_github()` when GitHub is selected.

| Source in preferences | Where it comes from | Function that fetches it |
| --- | --- | --- |
| Tech publications | TechCrunch RSS feed | `collect_rss()` |
| Hacker News | Hacker News RSS feed | `collect_rss()` |
| Research papers | arXiv Atom feed | `collect_rss()` |
| GitHub | GitHub repository search API | `collect_github()` |

```mermaid
flowchart TD
    PREFS["One user's topics and sources"]
    NEWS["search_tech_news()"]
    RESEARCH["search_research_papers()"]
    COMBINED["collect_news()"]
    NEWS_FEEDS["collect_rss()"]
    RESEARCH_FEED["collect_rss()"]
    GITHUB["collect_github()"]
    CRUNCH["TechCrunch RSS feed"]
    HN["Hacker News RSS feed"]
    ARXIV["arXiv Atom feed"]
    GITHUB_API["GitHub repository search API"]
    SELECT["select_articles()<br/>Match topics and sources, deduplicate URLs"]

    PREFS --> NEWS --> NEWS_FEEDS
    PREFS --> RESEARCH --> COMBINED
    NEWS_FEEDS -->|Tech publications selected| CRUNCH
    NEWS_FEEDS -->|Hacker News selected| HN
    COMBINED -->|Research papers selected| RESEARCH_FEED --> ARXIV
    COMBINED -->|GitHub selected| GITHUB --> GITHUB_API
    CRUNCH --> SELECT
    HN --> SELECT
    ARXIV --> SELECT
    GITHUB_API --> SELECT
```

Both tools call `select_articles()` to keep entries that match the user's topics and sources. If several entries share a URL, it keeps the newest one and returns the matches newest first.

## Sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as Next.js
    participant API as FastAPI
    participant DB as Supabase
    participant S as Scheduler
    participant AI as AI Orchestrator
    participant MCP as MCP Server
    participant EXT as External Sources
    participant PY as Python Intelligence Engine
    participant E as Resend

    User->>UI: Select preferred topics
    UI->>API: Save preferences
    API->>DB: Store preferences
    DB-->>API: Success
    API-->>UI: Preferences saved

    Note over S,E: Every morning

    S->>AI: Trigger daily workflow
    AI->>MCP: get_user_preferences()
    MCP->>DB: Retrieve preferences
    DB-->>MCP: User preferences
    MCP-->>AI: Preferred topics and sources

    AI->>MCP: search_tech_news(preferences)
    MCP->>EXT: Search relevant news
    EXT-->>MCP: Latest articles
    MCP-->>AI: Collected articles

    AI->>PY: Process articles
    PY->>PY: Extract content
    PY->>PY: Generate embeddings
    PY->>PY: Remove duplicates
    PY->>PY: Cross-reference evidence
    PY->>PY: Rank news
    PY->>DB: Store processed results
    PY-->>AI: Selected news

    AI->>AI: Generate newsletter
    AI->>E: Send email
    E-->>User: Daily tech newsletter
```

## File Structure

The planned layout keeps the dashboard in `frontend/` and the API, MCP server, and digest processing in `backend/`.

```text
ai_morning_digest/
├── frontend/
│   ├── package.json
│   └── src/app/page.tsx      # Next.js preference dashboard
├── backend/
│   ├── pyproject.toml
│   ├── .python-version
│   ├── api/                 # FastAPI preference endpoints
│   ├── mcp_server/          # Custom MCP server
│   ├── collectors/          # RSS, APIs, web search
│   ├── embeddings/          # Vector generation
│   ├── verification/        # Evidence evaluation
│   ├── ranking/             # Scoring algorithm
│   ├── database/            # Database operations
│   ├── ai/                  # LLM integration
│   ├── email/               # Newsletter templates
│   ├── trigger/             # Proposed entry points for scheduled execution
│   │   ├── collect-news.ts
│   │   ├── process-news.ts
│   │   └── daily-digest.ts
│   └── supabase/migrations/
├── docs/
├── tests/
├── .github/workflows/
└── README.md
```

## Stack

### Frontend

| Component | Planned stack and role |
| --- | --- |
| Preference dashboard | Next.js, React, and TypeScript render the page and track the user's selections. |
| Form controls and styling | shadcn/ui provides controls for topics, sources, evidence level, and delivery time. Tailwind CSS styles the form. |
| Preference submission | The dashboard sends JSON over HTTP to the FastAPI preferences endpoint and displays confirmation after a successful save. |

### Backend

| Component | Planned stack and role |
| --- | --- |
| Preferences API | Python with FastAPI for HTTP endpoints and Pydantic for request validation. |
| Database | Supabase PostgreSQL stores user preferences, stories, and evidence. The pgvector extension stores article embeddings. |
| Scheduling and orchestration | Cron or Prefect triggers the daily Python workflow. The scheduler choice is open. PydanticAI coordinates the workflow with an LLM. |
| MCP server | Python and FastMCP expose four tools in `backend/mcp_server/`. The orchestrator calls `get_user_preferences` to read from Supabase, `search_tech_news` and `search_research_papers` to find sources, and `get_article_content` to fetch article text. |
| Article processing | Trafilatura extracts article text. Sentence Transformers generates embeddings for duplicate detection. Python code cross-references evidence and ranks stories. |
| Newsletter delivery | An LLM summarizes the selected stories with citations. Jinja2 renders the email, and Resend delivers it. |
