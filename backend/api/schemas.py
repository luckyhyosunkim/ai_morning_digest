from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator


Topic = Literal[
    "Artificial intelligence", "Machine Learning", "Startups",
    "Cybersecurity", "Robotics", "Space", "Semiconductors",
]
Source = Literal[
    "Tech publications", "Research papers", "GitHub",
    "Company blogs", "Independent writers",
]


class PreferencesRequest(BaseModel):
    topics: list[Topic] = Field(min_length=1)
    sources: list[Source] = Field(min_length=1)
    evidence_level: Literal["exploratory", "balanced", "strict"]
    delivery_time: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    timezone: str

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(
                "Use a time zone such as Europe/Stockholm") from exc
        return value
