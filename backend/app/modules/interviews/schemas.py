import enum
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from app.core.schemas import BoundedDatetime, Name
from app.modules.interviews.models import InterviewOutcome, InterviewType


class InterviewView(enum.StrEnum):
    all = "all"
    upcoming = "upcoming"
    past = "past"
    questions = "questions"


class InterviewParentType(enum.StrEnum):
    job = "job"
    research = "research"


def _blank_to_none(value: str | None) -> str | None:
    return value if value and value.strip() else None


Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
LongText = Annotated[str, Field(max_length=50_000)]
OptionalShort = Annotated[Short | None, AfterValidator(_blank_to_none)]
OptionalLongText = Annotated[LongText | None, AfterValidator(_blank_to_none)]
Minutes = Annotated[int, Field(ge=5, le=1440)]
Rating = Annotated[int, Field(ge=1, le=5)]


class _InterviewFields(BaseModel):
    scheduled_at: BoundedDatetime | None = None
    duration_minutes: Minutes | None = None
    location: OptionalShort = None
    interviewers: OptionalShort = None
    rating: Rating | None = None
    questions: OptionalLongText = None
    notes: OptionalLongText = None


class InterviewCreate(_InterviewFields):
    title: Name
    interview_type: InterviewType = InterviewType.other
    outcome: InterviewOutcome = InterviewOutcome.pending
    thank_you_sent: bool = False


class InterviewUpdate(_InterviewFields):
    """Only fields present in the body change; an explicit null clears an optional field."""

    title: Name | None = None
    interview_type: InterviewType | None = None
    outcome: InterviewOutcome | None = None
    thank_you_sent: bool | None = None

    @field_validator("title", "interview_type", "outcome", "thank_you_sent", mode="before")
    @classmethod
    def _required_fields_cannot_be_null(cls, v: object) -> object:
        if v is None:
            raise ValueError("cannot be null")
        return v


class InterviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_id: uuid.UUID | None
    research_id: uuid.UUID | None
    title: str
    interview_type: InterviewType
    scheduled_at: datetime | None
    duration_minutes: int | None
    location: str | None
    interviewers: str | None
    outcome: InterviewOutcome
    rating: int | None
    questions: str | None
    notes: str | None
    thank_you_sent: bool
    created_at: datetime
    updated_at: datetime


class InterviewFilters(BaseModel):
    view: InterviewView = InterviewView.all
    interview_type: InterviewType | None = None
    outcome: InterviewOutcome | None = None
    parent_type: InterviewParentType | None = None
    min_rating: Rating | None = None


class InterviewListItemOut(InterviewOut):
    parent_type: Literal["job", "research"]
    parent_id: uuid.UUID
    parent_title: str
    parent_subtitle: str
