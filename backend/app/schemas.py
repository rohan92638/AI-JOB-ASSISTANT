"""Shapes of the data the API receives and returns (checked automatically by FastAPI)."""
from typing import Optional

from pydantic import BaseModel, Field


class Profile(BaseModel):
    skills: list[str] = Field(default_factory=list)
    experience_years: float = 0
    education: list[str] = Field(default_factory=list)
    job_titles: list[str] = Field(default_factory=list)
    location: Optional[str] = None


class UploadResponse(BaseModel):
    profile: Profile
    resume_text: str
    filename: str
    warnings: list[str] = Field(default_factory=list)


class SearchRequest(BaseModel):
    profile: Profile
    resume_text: str = Field("", max_length=50_000)
    query: Optional[str] = Field(None, max_length=120, description="Override the job title to search")
    location: Optional[str] = Field(None, max_length=80)
    remote_only: bool = False


class SearchResponse(BaseModel):
    jobs: list[dict]
    total: int
    sources: dict[str, str]
    query: dict
    demo_mode: bool
    matcher: str
    skill_gap: list[dict]
