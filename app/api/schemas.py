import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

CATEGORIES = ("network", "access", "hardware", "software", "database")
PRIORITIES = ("low", "medium", "high", "critical")


class TicketIn(BaseModel):
    text: str = Field(min_length=5, max_length=4000)
    affected_users: int | None = Field(default=None, ge=0, le=1_000_000)
    site: str | None = Field(default=None, max_length=80)


class FeedbackIn(BaseModel):
    decision: Literal["approve", "edit", "reject"]
    corrected_category: Literal["network", "access", "hardware", "software", "database"] | None = None
    corrected_priority: Literal["low", "medium", "high", "critical"] | None = None
    edited_recommendation: str | None = Field(default=None, max_length=4000)
    comment: str = Field(default="", max_length=2000)


class SearchIn(BaseModel):
    query: str = Field(min_length=3, max_length=500)
    k: int = Field(default=5, ge=1, le=10)
    category: Literal["network", "access", "hardware", "software", "database"] | None = None


class IngestIn(BaseModel):
    file_name: str = Field(description="e.g. network_wifi.md; must start with a category and an underscore")
    content: str = Field(min_length=20, max_length=50_000)
    version: str = Field(default="1", max_length=10)

    @field_validator("file_name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        if not re.fullmatch(r"(network|access|hardware|software|database)_[a-z0-9_]{1,40}\.md", value):
            raise ValueError("use <category>_<name>.md with lowercase letters, digits and underscores")
        return value
