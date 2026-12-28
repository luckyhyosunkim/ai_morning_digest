import json
import os
import re
import subprocess
from urllib.parse import urlparse
from uuid import UUID

import httpx

from api.schemas import PreferencesRequest
from database.preferences import normalize_delivery_time


class DigestPreferences(PreferencesRequest):
    user_id: UUID


COLUMNS = "user_id,topics,sources,evidence_level,delivery_time,timezone"


def _cli_page(url: str, after: UUID | None) -> list[dict]:
    project = re.fullmatch(r"([a-z0-9]+)\.supabase\.co",
                           urlparse(url).hostname or "")
    if not project:
        raise ValueError("CLI mode requires a hosted Supabase project URL.")
    # The cursor is a validated UUID from the previous page.
    where = f"where user_id > '{after}'" if after else ""
    sql = f"select {COLUMNS} from public.user_preferences {where} order by user_id limit 500"

    # Python can execute the cli below, instead of you being type in termial.
    # Your Python program is starting another program.
    # That's what subprocess does.
    result = subprocess.run(
        ["supabase", "db", "query",
            f"--remote={project[1]}", "--read-only", "-o", "json", sql],
        capture_output=True, text=True, timeout=60, check=True,
    )
    # The CLI wraps the row list in an object when it detects an agent.
    result_data = json.loads(result.stdout)
    return result_data["rows"] if isinstance(result_data, dict) else result_data


def load_digest_preferences(*, use_cli: bool = False) -> list[DigestPreferences]:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SECRET_KEY")
    if not url:
        raise RuntimeError("Set SUPABASE_URL in backend/.env.")
    if not use_cli and not key:
        raise RuntimeError(
            "Set SUPABASE_SECRET_KEY in backend/.env or use --cli with supabase login.")

    preferences: list[DigestPreferences] = []
    with httpx.Client(timeout=30) as client:
        while True:
            after = preferences[-1].user_id if preferences else None
            if use_cli:
                rows = _cli_page(url, after)
            else:
                params = {"select": COLUMNS,
                          "order": "user_id.asc", "limit": "500"}
                if after:
                    params["user_id"] = f"gt.{after}"
                response = client.get(
                    f"{url.rstrip('/')}/rest/v1/user_preferences",
                    headers={"apikey": key}, params=params,
                )
                response.raise_for_status()
                rows = response.json()
            if not isinstance(rows, list):
                raise ValueError("Expected a list of preferences.")
            if not rows:
                break
            for row in rows:
                item = DigestPreferences.model_validate(
                    normalize_delivery_time(row))
                if preferences and item.user_id <= preferences[-1].user_id:
                    raise ValueError("Unexpected preference ordering.")
                preferences.append(item)
            if use_cli and len(rows) < 500:
                break
    return preferences
