import logging
import os
import re
from collections.abc import AsyncIterator
from pathlib import Path
from uuid import UUID

import httpx
from dotenv import load_dotenv
from fastapi import HTTPException

from api.schemas import PreferencesRequest

logger = logging.getLogger(__name__)

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)


async def supabase_client() -> AsyncIterator[httpx.AsyncClient]:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
    if not url or not key:
        raise HTTPException(503, "Supabase is not configured.")
    async with httpx.AsyncClient(base_url=url.rstrip("/") + "/", headers={"apikey": key}) as client:
        yield client


async def request(client: httpx.AsyncClient, method: str, path: str, token: str,
                  *, prefer: str | None = None, **kwargs) -> httpx.Response:
    headers = {"Authorization": f"Bearer {token}"}
    if prefer:
        headers["Prefer"] = prefer
    try:
        response = await client.request(method, path, headers=headers, **kwargs)
    except httpx.RequestError as exc:
        raise HTTPException(503, "Supabase is unavailable.") from exc
    if response.status_code == 401 or (path == "auth/v1/user" and response.status_code == 403):
        raise HTTPException(401, "Invalid or expired access token.", headers={"WWW-Authenticate": "Bearer"})
    if response.status_code == 403:
        raise HTTPException(403, "Access to preferences was denied.")
    if not response.is_success:
        # Supabase error details can include the entire rejected preference row.
        try:
            error = response.json()
        except ValueError:
            error = None
        code = error.get("code") if isinstance(error, dict) else None
        message = error.get("message") if isinstance(error, dict) else None
        constraint = re.search(r'constraint "(user_preferences_[a-z_]+)"', message) if isinstance(message, str) else None
        logger.error(
            "Supabase %s %s failed (HTTP %s, code=%s, constraint=%s)",
            method, path, response.status_code,
            code if isinstance(code, str) and re.fullmatch(r"[A-Z0-9]{5}|PGRST[0-9]{3}", code) else "unknown",
            constraint.group(1) if constraint else "unknown",
        )
        raise HTTPException(502, "Supabase could not complete the request.")
    return response


async def current_user_id(client: httpx.AsyncClient, token: str) -> str:
    response = await request(client, "GET", "auth/v1/user", token)
    try:
        return str(UUID(response.json()["id"]))
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(502, "Supabase returned an invalid user.") from exc


def normalize_preferences(row: dict) -> dict:
    # Older databases can still return the retired choice before migration.
    sources = row.get("sources")
    if isinstance(sources, list) and "Social media" in sources:
        row = {**row, "sources": [source for source in sources if source != "Social media"]}
    # PostgreSQL returns seconds, while the dashboard uses HH:MM.
    time = row["delivery_time"]
    if isinstance(time, str) and len(time) == 8 and time.endswith(":00"):
        return {**row, "delivery_time": time[:5]}
    return row


def read_preferences(response: httpx.Response, *, allow_missing: bool = False) -> PreferencesRequest:
    try:
        rows = response.json()
        if allow_missing and rows == []:
            raise HTTPException(404, "No preferences saved yet.")
        if not isinstance(rows, list) or len(rows) != 1:
            raise ValueError("Expected one preference record.")
        return PreferencesRequest.model_validate(normalize_preferences(rows[0]))
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise HTTPException(502, "Supabase returned invalid preferences.") from exc


async def save_preferences(client: httpx.AsyncClient, token: str, preferences: PreferencesRequest) -> PreferencesRequest:
    user_id = await current_user_id(client, token)
    response = await request(
        client, "POST", "rest/v1/user_preferences", token,
        params={"on_conflict": "user_id"},
        prefer="resolution=merge-duplicates,return=representation",
        json={**preferences.model_dump(), "user_id": user_id},
    )
    return read_preferences(response)


async def get_preferences(client: httpx.AsyncClient, token: str) -> PreferencesRequest:
    user_id = await current_user_id(client, token)
    response = await request(
        client, "GET", "rest/v1/user_preferences", token,
        params={"user_id": f"eq.{user_id}", "select": "topics,sources,evidence_level,delivery_time,timezone"},
    )
    return read_preferences(response, allow_missing=True)
