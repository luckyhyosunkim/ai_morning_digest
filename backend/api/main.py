from fastapi import FastAPI

from .schemas import PreferencesRequest

app = FastAPI()


@app.post("/api/preferences")
def validate_preferences(preferences: PreferencesRequest):
    return {"status": "validated", "preferences": preferences}
