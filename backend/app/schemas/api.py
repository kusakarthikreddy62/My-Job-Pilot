from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from app.services.link_check import is_safe_url_syntax

Status = Literal["saved", "interested", "applied", "assessment", "interview", "offer", "rejected", "withdrawn"]


class ApplicationIn(BaseModel):
    company: str = Field(min_length=1, max_length=300)
    job_title: str = Field(min_length=1, max_length=300)
    job_url: HttpUrl | None = None
    status: Status = "saved"
    applied_on: date | None = None
    interview_date: date | None = None
    reminder_date: date | None = None
    notes: str | None = Field(default=None, max_length=5000)

    @field_validator("job_url")
    @classmethod
    def validate_job_url(cls, v: HttpUrl | None) -> HttpUrl | None:
        if v is not None and not is_safe_url_syntax(str(v)):
            raise ValueError("must be a safe public HTTP or HTTPS URL")
        return v

    @field_validator("company", "job_title")
    @classmethod
    def strip_required(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("must not be blank")
        return v


class ApplicationUpdate(BaseModel):
    company: str | None = Field(default=None, min_length=1, max_length=300)
    job_title: str | None = Field(default=None, min_length=1, max_length=300)
    job_url: HttpUrl | None = None
    status: Status | None = None
    applied_on: date | None = None
    interview_date: date | None = None
    reminder_date: date | None = None
    notes: str | None = Field(default=None, max_length=5000)

    @field_validator("job_url")
    @classmethod
    def validate_job_url(cls, v: HttpUrl | None) -> HttpUrl | None:
        if v is not None and not is_safe_url_syntax(str(v)):
            raise ValueError("must be a safe public HTTP or HTTPS URL")
        return v


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    from_status: str | None
    to_status: str
    at: datetime


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    company: str
    job_title: str
    job_url: str | None
    status: str
    applied_on: date | None
    interview_date: date | None
    reminder_date: date | None
    notes: str | None
    saved_job_id: int | None
    created_at: datetime
    updated_at: datetime


class ApplicationDetail(ApplicationOut):
    history: list[EventOut] = []


class JobIn(BaseModel):
    """A job exactly as shown on a job card (all optional fields stay optional)."""
    source: str = Field(max_length=40)
    title: str = Field(min_length=1, max_length=300)
    company: str = Field(min_length=1, max_length=300)
    url: HttpUrl
    location: str | None = Field(default=None, max_length=300)
    work_mode: str | None = None
    job_type: str | None = None
    salary_text: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=20000)
    skills: list[str] = Field(default_factory=list, max_length=60)
    posted_at: str | None = None
    last_checked: str | None = Field(default=None, max_length=40)
    dedupe_key: str = Field(max_length=300)

    @field_validator("url")
    @classmethod
    def validate_job_url(cls, v: HttpUrl) -> HttpUrl:
        if not is_safe_url_syntax(str(v)):
            raise ValueError("must be a safe public HTTP or HTTPS URL")
        return v


class SavedJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source: str
    title: str
    company: str
    location: str | None
    work_mode: str | None
    job_type: str | None
    salary_text: str | None
    url: str
    description: str | None
    skills: list
    posted_at: str | None
    last_checked: str | None
    dedupe_key: str
    saved_at: datetime


class LinkIn(BaseModel):
    url: HttpUrl

    @field_validator("url")
    @classmethod
    def validate_link(cls, v: HttpUrl) -> HttpUrl:
        if not is_safe_url_syntax(str(v)):
            raise ValueError("must be a safe public HTTP or HTTPS URL")
        return v


class Preferences(BaseModel):
    keywords: str = Field(default="", max_length=200)
    location: str = Field(default="", max_length=100)
    experience: Literal["", "fresher", "experienced"] = ""
    job_type: Literal["", "full_time", "internship", "part_time", "contract"] = ""
    work_mode: Literal["", "remote", "hybrid"] = ""


class AptitudeSubmit(BaseModel):
    session_id: str | None = Field(default=None, max_length=40)
    answers: dict[str, int] = Field(max_length=100)


class ReviewedIn(BaseModel):
    item_id: str = Field(max_length=60)
    category: str | None = Field(default=None, max_length=60)
    correct: bool | None = None


class JobInterviewIn(BaseModel):
    job_title: str = Field(min_length=1, max_length=300)
    description: str = Field(min_length=30, max_length=15000)


class CompanyInterviewIn(BaseModel):
    company: str = Field(min_length=1, max_length=120)
    role: str = Field(min_length=1, max_length=120)


class FeedbackIn(BaseModel):
    question: str = Field(min_length=3, max_length=600)
    answer: str = Field(min_length=10, max_length=4000)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=10)
    context: str | None = Field(default=None, max_length=6000)


class DocxIn(BaseModel):
    text: str = Field(min_length=1, max_length=60000)
