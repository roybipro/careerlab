import uuid
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.deps import CurrentUser, DbSession, require_csrf
from app.core.lists import ListQuery, Page
from app.core.rate_limit import RateLimiter
from app.modules.interviews import service
from app.modules.interviews.models import JobInterview
from app.modules.interviews.schemas import (
    InterviewCreate,
    InterviewFilters,
    InterviewListItemOut,
    InterviewOut,
    InterviewUpdate,
)

router = APIRouter(tags=["interviews"], dependencies=[Depends(require_csrf)])

# Creating, editing and deleting rounds, per user across jobs and research. Far above what a
# person clicks; it stops a script or a stuck client from flooding the activity log.
_write_limiter = RateLimiter(limit=60, window_seconds=60)


def _limit_writes(user: CurrentUser) -> None:
    _write_limiter.check(str(user.id))


LimitWrites = Depends(_limit_writes)


@router.get("/interviews", response_model=Page[InterviewListItemOut])
def list_all_interviews(
    params: ListQuery,
    filters: Annotated[InterviewFilters, Query()],
    user: CurrentUser,
    db: DbSession,
) -> Page[InterviewListItemOut]:
    return service.list_all_interviews(db, user, params, filters)


@router.get("/jobs/{job_id}/interviews", response_model=list[InterviewOut])
def list_interviews(job_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Sequence[JobInterview]:
    return service.list_interviews(db, user, job_id)


@router.post(
    "/jobs/{job_id}/interviews",
    status_code=201,
    response_model=InterviewOut,
    dependencies=[LimitWrites],
)
def create_interview(
    job_id: uuid.UUID, body: InterviewCreate, user: CurrentUser, db: DbSession
) -> JobInterview:
    return service.create_interview(db, user, job_id, body)


@router.patch(
    "/jobs/{job_id}/interviews/{interview_id}",
    response_model=InterviewOut,
    dependencies=[LimitWrites],
)
def update_interview(
    job_id: uuid.UUID,
    interview_id: uuid.UUID,
    body: InterviewUpdate,
    user: CurrentUser,
    db: DbSession,
) -> JobInterview:
    return service.update_interview(db, user, job_id, interview_id, body)


@router.delete(
    "/jobs/{job_id}/interviews/{interview_id}", status_code=204, dependencies=[LimitWrites]
)
def delete_interview(
    job_id: uuid.UUID, interview_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> None:
    service.delete_interview(db, user, job_id, interview_id)


@router.get("/research/{research_id}/interviews", response_model=list[InterviewOut])
def list_research_interviews(
    research_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> Sequence[JobInterview]:
    return service.list_research_interviews(db, user, research_id)


@router.post(
    "/research/{research_id}/interviews",
    status_code=201,
    response_model=InterviewOut,
    dependencies=[LimitWrites],
)
def create_research_interview(
    research_id: uuid.UUID, body: InterviewCreate, user: CurrentUser, db: DbSession
) -> JobInterview:
    return service.create_research_interview(db, user, research_id, body)


@router.patch(
    "/research/{research_id}/interviews/{interview_id}",
    response_model=InterviewOut,
    dependencies=[LimitWrites],
)
def update_research_interview(
    research_id: uuid.UUID,
    interview_id: uuid.UUID,
    body: InterviewUpdate,
    user: CurrentUser,
    db: DbSession,
) -> JobInterview:
    return service.update_research_interview(db, user, research_id, interview_id, body)


@router.delete(
    "/research/{research_id}/interviews/{interview_id}", status_code=204, dependencies=[LimitWrites]
)
def delete_research_interview(
    research_id: uuid.UUID, interview_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> None:
    service.delete_research_interview(db, user, research_id, interview_id)
