from typing import Annotated, Literal

import httpx
from fastapi import Depends, FastAPI
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from database import preferences as store

from .schemas import PreferencesRequest

app = FastAPI()
Credentials = Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())]
DatabaseClient = Annotated[httpx.AsyncClient, Depends(store.supabase_client)]


class SaveResult(BaseModel):
    status: Literal["saved"] = "saved"
    preferences: PreferencesRequest


@app.post("/api/preferences")
async def save_preferences(preferences: PreferencesRequest, credentials: Credentials, client: DatabaseClient) -> SaveResult:
    saved = await store.save_preferences(client, credentials.credentials, preferences)
    return SaveResult(preferences=saved)


@app.get("/api/preferences")
async def get_preferences(credentials: Credentials, client: DatabaseClient) -> PreferencesRequest:
    return await store.get_preferences(client, credentials.credentials)
