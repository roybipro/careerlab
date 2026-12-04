import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import SQLColumnExpression, and_, delete, func, or_, select, update
from sqlalchemy.orm import InstrumentedAttribute, Session
from sqlalchemy.orm.exc import StaleDataError

from app.core.errors import AppError, not_found
from app.core.lists import ListParams, Page, contains
from app.modules.activity.service import log_activity
from app.modules.auth.models import User
from app.modules.entities import job_label, research_label
from app.modules.interviews.models import InterviewOutcome, JobInterview
from app.modules.interviews.schemas import (
    InterviewCreate,
    InterviewFilters,
    InterviewListItemOut,
    InterviewOut,
    InterviewParentType,
    InterviewUpdate,
    InterviewView,
)
from app.modules.jobs.models import JobApplication
from app.modules.research.models import ResearchOpportunity

# A parent's rounds are listed in full; this only stops runaway growth.
MAX_INTERVIEWS_PER_PARENT = 100
MAX_INTERVIEWS_PER_JOB = MAX_INTERVIEWS_PER_PARENT

SORT_FIELDS: dict[str, SQLColumnExpression[Any]] = {
    "scheduled_at": JobInterview.scheduled_at,
    "created_at": JobInterview.created_at,
    "updated_at": JobInterview.updated_at,
    "rating": JobInterview.rating,
    "title": JobInterview.title,
}


@dataclass(frozen=True)
class _ParentSpec[P: (JobApplication, ResearchOpportunity)]:
    entity_type: str
    noun: str
    model: type[P]
    fk_attr: str
    fk_col: InstrumentedAttribute[uuid.UUID | None]
    label_fn: Callable[[P], str]


_JOB_SPEC = _ParentSpec(
    entity_type="job",
    noun="job",
    model=JobApplication,
    fk_attr="job_id",
    fk_col=JobInterview.job_id,
    label_fn=job_label,
)

_RESEARCH_SPEC = _ParentSpec(
    entity_type="research",
    noun="research opportunity",
    model=ResearchOpportunity,
    fk_attr="research_id",
    fk_col=JobInterview.research_id,
    label_fn=research_label,
)


def _get_parent[P: (JobApplication, ResearchOpportunity)](
    db: Session,
    user: User,
    spec: _ParentSpec[P],
    parent_id: uuid.UUID,
    *,
    for_update: bool = False,
) -> P:
    stmt = select(spec.model).where(spec.model.id == parent_id, spec.model.user_id == user.id)
    if for_update:
        stmt = stmt.with_for_update()
    parent = db.scalar(stmt)
    if parent is None:
        raise not_found()
    return parent


def _get_round[P: (JobApplication, ResearchOpportunity)](
    db: Session,
    user: User,
    spec: _ParentSpec[P],
    parent_id: uuid.UUID,
    interview_id: uuid.UUID,
) -> JobInterview:
    interview = db.scalar(
        select(JobInterview).where(
            JobInterview.id == interview_id,
            spec.fk_col == parent_id,
            JobInterview.user_id == user.id,
        )
    )
    if interview is None:
        raise not_found()
    return interview


def _log_scheduled[P: (JobApplication, ResearchOpportunity)](
    db: Session,
    user: User,
    spec: _ParentSpec[P],
    parent: P,
    interview: JobInterview,
) -> None:
    assert interview.scheduled_at is not None
    log_activity(
        db,
        user,
        spec.entity_type,
        parent.id,
        "interview_scheduled",
        spec.label_fn(parent),
        interview_at=interview.scheduled_at.isoformat(),
        round=interview.title,
    )


def _list_for_parent[P: (JobApplication, ResearchOpportunity)](
    db: Session, user: User, spec: _ParentSpec[P], parent_id: uuid.UUID
) -> Sequence[JobInterview]:
    _get_parent(db, user, spec, parent_id)
    return db.scalars(
        select(JobInterview)
        .where(JobInterview.user_id == user.id, spec.fk_col == parent_id)
        # Scheduled rounds in date order, then undated ones in the order they were added.
        .order_by(
            JobInterview.scheduled_at.asc().nulls_last(),
            JobInterview.created_at.asc(),
            JobInterview.id.asc(),
        )
        .limit(MAX_INTERVIEWS_PER_PARENT)
    ).all()


def _create_for_parent[P: (JobApplication, ResearchOpportunity)](
    db: Session, user: User, spec: _ParentSpec[P], parent_id: uuid.UUID, data: InterviewCreate
) -> JobInterview:
    parent = _get_parent(db, user, spec, parent_id, for_update=True)
    count = db.scalar(
        select(func.count())
        .select_from(JobInterview)
        .where(JobInterview.user_id == user.id, spec.fk_col == parent.id)
    )
    if (count or 0) >= MAX_INTERVIEWS_PER_PARENT:
        raise AppError(
            422,
            "too_many",
            f"A {spec.noun} can have at most {MAX_INTERVIEWS_PER_PARENT} interview rounds",
        )
    parent_kw: dict[str, Any] = {spec.fk_attr: parent.id}
    interview = JobInterview(user_id=user.id, **parent_kw, **data.model_dump())
    db.add(interview)
    parent.updated_at = func.now()
    db.flush()
    if interview.scheduled_at is not None and interview.outcome != InterviewOutcome.cancelled:
        _log_scheduled(db, user, spec, parent, interview)
    db.commit()
    return interview


def _update_for_parent[P: (JobApplication, ResearchOpportunity)](
    db: Session,
    user: User,
    spec: _ParentSpec[P],
    parent_id: uuid.UUID,
    interview_id: uuid.UUID,
    data: InterviewUpdate,
) -> JobInterview:
    parent = _get_parent(db, user, spec, parent_id)
    interview = _get_round(db, user, spec, parent_id, interview_id)
    changes = {
        k: v for k, v in data.model_dump(exclude_unset=True).items() if getattr(interview, k) != v
    }
    if changes:
        was_cancelled = interview.outcome == InterviewOutcome.cancelled
        for field, value in changes.items():
            setattr(interview, field, value)
        parent.updated_at = func.now()
        # Log when a live round gets a new time, or a cancelled round is revived.
        rescheduled = changes.get("scheduled_at") is not None
        revived = was_cancelled and interview.scheduled_at is not None
        if interview.outcome != InterviewOutcome.cancelled and (rescheduled or revived):
            _log_scheduled(db, user, spec, parent, interview)
        try:
            db.commit()
        except StaleDataError:
            # A concurrent request deleted the round (or its parent) after we loaded it:
            # the UPDATE matched no row. Report it as gone rather than a 500.
            db.rollback()
            raise not_found() from None
    return interview


def _delete_for_parent[P: (JobApplication, ResearchOpportunity)](
    db: Session,
    user: User,
    spec: _ParentSpec[P],
    parent_id: uuid.UUID,
    interview_id: uuid.UUID,
) -> None:
    parent = _get_parent(db, user, spec, parent_id)
    _get_round(db, user, spec, parent_id, interview_id)  # 404 if it never existed
    # Bulk statements are no-ops if a concurrent request already removed the round (or
    # its parent), where session.delete()/attribute flushes would hit StaleDataError.
    db.execute(
        delete(JobInterview).where(
            JobInterview.id == interview_id,
            JobInterview.user_id == user.id,
            spec.fk_col == parent_id,
        )
    )
    db.execute(
        update(spec.model)
        .where(spec.model.id == parent.id, spec.model.user_id == user.id)
        .values(updated_at=func.now())
    )
    db.commit()


def list_interviews(db: Session, user: User, job_id: uuid.UUID) -> Sequence[JobInterview]:
    return _list_for_parent(db, user, _JOB_SPEC, job_id)


def create_interview(
    db: Session, user: User, job_id: uuid.UUID, data: InterviewCreate
) -> JobInterview:
    return _create_for_parent(db, user, _JOB_SPEC, job_id, data)


def update_interview(
    db: Session, user: User, job_id: uuid.UUID, interview_id: uuid.UUID, data: InterviewUpdate
) -> JobInterview:
    return _update_for_parent(db, user, _JOB_SPEC, job_id, interview_id, data)


def delete_interview(db: Session, user: User, job_id: uuid.UUID, interview_id: uuid.UUID) -> None:
    _delete_for_parent(db, user, _JOB_SPEC, job_id, interview_id)


def list_research_interviews(
    db: Session, user: User, research_id: uuid.UUID
) -> Sequence[JobInterview]:
    return _list_for_parent(db, user, _RESEARCH_SPEC, research_id)


def create_research_interview(
    db: Session, user: User, research_id: uuid.UUID, data: InterviewCreate
) -> JobInterview:
    return _create_for_parent(db, user, _RESEARCH_SPEC, research_id, data)


def update_research_interview(
    db: Session,
    user: User,
    research_id: uuid.UUID,
    interview_id: uuid.UUID,
    data: InterviewUpdate,
) -> JobInterview:
    return _update_for_parent(db, user, _RESEARCH_SPEC, research_id, interview_id, data)


def delete_research_interview(
    db: Session, user: User, research_id: uuid.UUID, interview_id: uuid.UUID
) -> None:
    _delete_for_parent(db, user, _RESEARCH_SPEC, research_id, interview_id)


def _to_list_item(
    interview: JobInterview,
    job: JobApplication | None,
    research: ResearchOpportunity | None,
) -> InterviewListItemOut:
    base = InterviewOut.model_validate(interview).model_dump()
    if job is not None:
        return InterviewListItemOut(
            **base,
            parent_type="job",
            parent_id=job.id,
            parent_title=job_label(job),
            parent_subtitle=job.company_name,
        )
    assert research is not None
    return InterviewListItemOut(
        **base,
        parent_type="research",
        parent_id=research.id,
        parent_title=research_label(research),
        parent_subtitle=research.organization,
    )


def list_all_interviews(
    db: Session,
    user: User,
    params: ListParams,
    filters: InterviewFilters,
    *,
    now: datetime | None = None,
) -> Page[InterviewListItemOut]:
    instant = datetime.now(UTC) if now is None else now.astimezone(UTC)
    stmt = (
        select(JobInterview, JobApplication, ResearchOpportunity)
        .outerjoin(
            JobApplication,
            and_(JobApplication.id == JobInterview.job_id, JobApplication.user_id == user.id),
        )
        .outerjoin(
            ResearchOpportunity,
            and_(
                ResearchOpportunity.id == JobInterview.research_id,
                ResearchOpportunity.user_id == user.id,
            ),
        )
        .where(
            JobInterview.user_id == user.id,
            or_(JobApplication.id.is_not(None), ResearchOpportunity.id.is_not(None)),
        )
    )

    default_sort = "-scheduled_at"
    match filters.view:
        case InterviewView.upcoming:
            stmt = stmt.where(
                JobInterview.outcome == InterviewOutcome.pending,
                JobInterview.scheduled_at > instant,
            )
            default_sort = "scheduled_at"
        case InterviewView.past:
            # Complement of "upcoming" among dated rounds (dashboard/digest/nudges use > now).
            stmt = stmt.where(
                or_(
                    JobInterview.scheduled_at <= instant,
                    JobInterview.outcome != InterviewOutcome.pending,
                )
            )
        case InterviewView.questions:
            stmt = stmt.where(JobInterview.questions.is_not(None))
        case InterviewView.all:
            pass

    if params.q:
        stmt = stmt.where(
            or_(
                contains(JobInterview.title, params.q),
                contains(JobInterview.questions, params.q),
                contains(JobInterview.notes, params.q),
                contains(JobInterview.interviewers, params.q),
                contains(JobApplication.company_name, params.q),
                contains(JobApplication.position_title, params.q),
                contains(ResearchOpportunity.title, params.q),
                contains(ResearchOpportunity.organization, params.q),
            )
        )
    if filters.interview_type is not None:
        stmt = stmt.where(JobInterview.interview_type == filters.interview_type)
    if filters.outcome is not None:
        stmt = stmt.where(JobInterview.outcome == filters.outcome)
    if filters.parent_type == InterviewParentType.job:
        stmt = stmt.where(JobInterview.job_id.is_not(None))
    elif filters.parent_type == InterviewParentType.research:
        stmt = stmt.where(JobInterview.research_id.is_not(None))
    if filters.min_rating is not None:
        stmt = stmt.where(JobInterview.rating >= filters.min_rating)

    sort = params.sort or default_sort
    name = sort.removeprefix("-")
    column = SORT_FIELDS.get(name)
    if column is None:
        raise AppError(
            422,
            "validation_error",
            f"Cannot sort by '{name}'",
            {"allowed": sorted(SORT_FIELDS)},
        )
    ordering = column.desc() if sort.startswith("-") else column.asc()
    tiebreakers: tuple[SQLColumnExpression[Any], ...] = (
        (JobInterview.id.desc(),)
        if name == "created_at"
        else (JobInterview.created_at.desc(), JobInterview.id.desc())
    )

    total = db.scalar(stmt.with_only_columns(func.count()).order_by(None)) or 0
    rows = db.execute(
        stmt.order_by(ordering.nulls_last(), *tiebreakers)
        .offset((params.page - 1) * params.page_size)
        .limit(params.page_size)
    ).all()
    items = [_to_list_item(interview, job, research) for interview, job, research in rows]
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)
