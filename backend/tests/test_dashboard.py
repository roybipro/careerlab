"""Dashboard tests use a fixed `now` passed to the service.

Without `today`, "today" is the UTC date of `now`.
"""

import uuid
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.activity.models import ActivityLog
from app.modules.auth.models import User
from app.modules.contacts.models import Contact
from app.modules.dashboard import service
from app.modules.interviews.models import InterviewOutcome, InterviewType, JobInterview
from app.modules.jobs.models import JobApplication, JobSource, JobStatus
from app.modules.reminders.models import Reminder
from app.modules.research.models import ResearchOpportunity, ResearchStatus
from tests.conftest import register_user

DASHBOARD = "/api/v1/dashboard"
NOW = datetime(2026, 11, 6, 12, 0, tzinfo=UTC)
TODAY = NOW.date()

STAT_KEYS = [
    "total_jobs",
    "total_research",
    "in_progress",
    "interviews_scheduled",
    "offers",
    "rejected",
    "upcoming_deadlines",
    "pending_follow_ups",
]
# Research project numbers are tested in test_projects_dashboard.py.
SUMMARY_KEYS = [*STAT_KEYS, "active_research_projects"]


def days(n: int) -> date:
    return TODAY + timedelta(days=n)


def make_user(db: Session, email: str = "ana@x.com") -> User:
    user = User(full_name="Ana Lima", email=email, password_hash="x")
    db.add(user)
    db.commit()
    return user


def add(db: Session, user: User, kind: str, **fields: Any) -> Any:
    """Insert one record owned by `user`. `kind` is job, research, reminder, contact."""
    n = uuid.uuid4().hex[:6]
    match kind:
        case "job":
            row: Any = JobApplication(
                user_id=user.id,
                company_name=f"Co {n}",
                position_title="Engineer",
                **fields,
            )
        case "research":
            row = ResearchOpportunity(
                user_id=user.id, title=f"Study {n}", organization=f"Uni {n}", **fields
            )
        case "reminder":
            row = Reminder(user_id=user.id, title=f"Remind {n}", **fields)
        case "contact":
            row = Contact(user_id=user.id, name=f"Person {n}", **fields)
        case _:
            raise AssertionError(kind)
    db.add(row)
    db.commit()
    return row


# Each case: the statistic, records that must count, records that must not.
# One entry is (kind, fields); every entry in `inside` adds exactly 1 to the statistic.
Seed = list[tuple[str, dict[str, Any]]]
CASES: dict[str, tuple[Seed, Seed]] = {
    "total_jobs": (
        [("job", {"status": JobStatus.wishlist}), ("job", {"status": JobStatus.rejected})],
        [("research", {})],
    ),
    "total_research": (
        [
            ("research", {"status": ResearchStatus.discovered}),
            ("research", {"status": ResearchStatus.archived}),
        ],
        [("job", {})],
    ),
    "in_progress": (
        [
            ("job", {"status": JobStatus.preparing}),
            ("job", {"status": JobStatus.applied}),
            ("job", {"status": JobStatus.assessment}),
            ("job", {"status": JobStatus.interview}),
        ],
        [
            ("job", {"status": JobStatus.wishlist}),
            ("job", {"status": JobStatus.offer}),
            ("job", {"status": JobStatus.rejected}),
            ("job", {"status": JobStatus.withdrawn}),
            ("research", {"status": ResearchStatus.applied}),
        ],
    ),
    "interviews_scheduled": (
        [
            ("job", {"interview_at": NOW + timedelta(minutes=1)}),
            ("job", {"interview_at": NOW + timedelta(days=30)}),
        ],
        [
            ("job", {"interview_at": NOW - timedelta(minutes=1)}),
            ("job", {"interview_at": NOW}),
            ("job", {"interview_at": None}),
        ],
    ),
    "offers": (
        [
            ("job", {"status": JobStatus.offer}),
            ("research", {"status": ResearchStatus.accepted}),
        ],
        [
            ("job", {"status": JobStatus.applied}),
            ("research", {"status": ResearchStatus.interview}),
        ],
    ),
    "rejected": (
        [
            ("job", {"status": JobStatus.rejected}),
            ("research", {"status": ResearchStatus.rejected}),
        ],
        [
            ("job", {"status": JobStatus.withdrawn}),
            ("research", {"status": ResearchStatus.archived}),
        ],
    ),
    "upcoming_deadlines": (
        [
            ("job", {"status": JobStatus.preparing, "deadline": days(0)}),
            ("job", {"status": JobStatus.wishlist, "deadline": days(14)}),
            ("research", {"deadline": days(14)}),
            ("reminder", {"due_at": NOW + timedelta(hours=1)}),
            ("reminder", {"due_at": NOW + timedelta(days=14)}),
        ],
        [
            ("job", {"deadline": days(-1)}),
            ("job", {"deadline": days(15)}),
            ("job", {"deadline": None}),
            ("research", {"deadline": days(-1)}),
            ("research", {"deadline": days(15)}),
            # Earlier today is overdue, not upcoming: reminders compare instants.
            ("reminder", {"due_at": NOW - timedelta(hours=6)}),
            ("reminder", {"due_at": NOW + timedelta(days=14, seconds=1)}),
            ("reminder", {"due_at": NOW + timedelta(hours=1), "is_completed": True}),
        ],
    ),
    "pending_follow_ups": (
        [
            ("job", {"status": JobStatus.applied, "follow_up_date": days(-3)}),
            ("job", {"status": JobStatus.interview, "follow_up_date": days(7)}),
            ("contact", {"next_follow_up_at": days(-1)}),
            ("contact", {"next_follow_up_at": days(7)}),
        ],
        [
            ("job", {"status": JobStatus.applied, "follow_up_date": days(8)}),
            ("job", {"status": JobStatus.applied, "follow_up_date": None}),
            ("job", {"status": JobStatus.rejected, "follow_up_date": days(-1)}),
            ("contact", {"next_follow_up_at": days(8)}),
            ("contact", {"next_follow_up_at": None}),
        ],
    ),
}


def test_empty_account_returns_zeros_and_12_empty_months(db):
    user = make_user(db)
    assert service.summary(db, user, NOW) == dict.fromkeys(SUMMARY_KEYS, 0)
    assert service.upcoming_deadlines(db, user, NOW) == []
    assert service.recent_activities(db, user) == []

    analytics = service.analytics(db, user, NOW)
    months = analytics["monthly"]
    assert [m["month"] for m in months] == [
        "2025-12", "2026-01", "2026-02", "2026-03", "2026-04", "2026-05",
        "2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11",
    ]  # fmt: skip
    assert all(m["jobs"] == 0 and m["research"] == 0 for m in months)
    assert {s["status"]: s["count"] for s in analytics["job_status"]} == {
        s.value: 0 for s in JobStatus
    }
    assert {s["status"]: s["count"] for s in analytics["research_status"]} == {
        s.value: 0 for s in ResearchStatus
    }
    assert analytics["funnel"] == {
        "jobs_total": 0,
        "jobs_applied": 0,
        "jobs_interviewing": 0,
        "jobs_offers": 0,
        "research_total": 0,
        "research_applied": 0,
        "research_interviewing": 0,
        "research_accepted": 0,
    }
    assert analytics["interviews"] == {
        "total": 0,
        "upcoming": 0,
        "passed": 0,
        "not_passed": 0,
        "pending": 0,
        "cancelled": 0,
        "average_rating": None,
        "by_type": [{"status": t.value, "count": 0} for t in InterviewType],
    }
    assert analytics["job_sources"] == []


@pytest.mark.parametrize("stat", STAT_KEYS)
def test_each_summary_number_matches_spec_definition(db, stat):
    user = make_user(db)
    other = make_user(db, "bob@x.com")
    inside, outside = CASES[stat]
    for kind, fields in inside + outside:
        add(db, user, kind, **fields)
    # Matching records of another user never count.
    for kind, fields in inside:
        add(db, other, kind, **fields)

    assert service.summary(db, user, NOW)[stat] == len(inside)


def test_deadline_today_is_upcoming_and_day_15_is_not(db):
    user = make_user(db)
    today = add(db, user, "job", deadline=days(0))
    last = add(db, user, "research", deadline=days(14))
    add(db, user, "job", deadline=days(15))
    add(db, user, "job", deadline=days(-1))

    items = service.upcoming_deadlines(db, user, NOW)
    assert [i["id"] for i in items] == [today.id, last.id]
    assert service.summary(db, user, NOW)["upcoming_deadlines"] == 2
    # Late in the UTC day the date still counts as today.
    late = NOW.replace(hour=23, minute=59)
    assert service.summary(db, user, late)["upcoming_deadlines"] == 2


def test_deadline_list_and_summary_count_return_the_same_set(db):
    user = make_user(db)
    inside, outside = CASES["upcoming_deadlines"]
    inside_rows = [add(db, user, kind, **fields) for kind, fields in inside]
    for kind, fields in outside:
        add(db, user, kind, **fields)

    items = service.upcoming_deadlines(db, user, NOW)
    assert len(items) == service.summary(db, user, NOW)["upcoming_deadlines"] == len(inside)
    assert {i["id"] for i in items} == {r.id for r in inside_rows}


def test_upcoming_deadlines_shape_and_order(db):
    user = make_user(db)
    job = add(db, user, "job", deadline=days(3))
    study = add(db, user, "research", deadline=days(1))
    linked = add(
        db,
        user,
        "reminder",
        due_at=NOW + timedelta(days=2, hours=5),
        related_type="job",
        related_id=job.id,
    )
    free = add(db, user, "reminder", due_at=NOW + timedelta(hours=3))

    items = service.upcoming_deadlines(db, user, NOW)
    assert [(i["kind"], i["id"]) for i in items] == [
        ("reminder", free.id),
        ("research_deadline", study.id),
        ("reminder", linked.id),
        ("job_deadline", job.id),
    ]
    by_id = {i["id"]: i for i in items}
    assert by_id[job.id]["title"] == f"Engineer at {job.company_name}"
    assert by_id[job.id]["due"] == days(3)
    assert (by_id[job.id]["related_type"], by_id[job.id]["related_id"]) == ("job", job.id)
    assert by_id[study.id]["title"] == f"{study.title} ({study.organization})"
    assert by_id[linked.id]["due"] == linked.due_at
    assert (by_id[linked.id]["related_type"], by_id[linked.id]["related_id"]) == ("job", job.id)
    assert (by_id[free.id]["related_type"], by_id[free.id]["related_id"]) == (None, None)


@pytest.mark.parametrize("status", ["offer", "rejected", "withdrawn"])
def test_inactive_records_do_not_count_as_upcoming_deadlines(db, status):
    user = make_user(db)
    add(db, user, "job", status=status, deadline=days(2))
    assert service.summary(db, user, NOW)["upcoming_deadlines"] == 0
    assert service.upcoming_deadlines(db, user, NOW) == []


@pytest.mark.parametrize("status", ["accepted", "rejected", "archived"])
def test_inactive_research_does_not_count_as_upcoming_deadline(db, status):
    user = make_user(db)
    add(db, user, "research", status=status, deadline=days(2))
    assert service.summary(db, user, NOW)["upcoming_deadlines"] == 0
    assert service.upcoming_deadlines(db, user, NOW) == []


def test_completed_reminders_do_not_count(db):
    user = make_user(db)
    add(db, user, "reminder", due_at=NOW + timedelta(days=1), is_completed=True)
    assert service.summary(db, user, NOW)["upcoming_deadlines"] == 0
    assert service.upcoming_deadlines(db, user, NOW) == []
    add(db, user, "reminder", due_at=NOW + timedelta(days=1))
    assert service.summary(db, user, NOW)["upcoming_deadlines"] == 1


def test_overdue_follow_ups_count_and_day_8_does_not(db):
    user = make_user(db)
    add(db, user, "job", status="applied", follow_up_date=days(-30))
    add(db, user, "contact", next_follow_up_at=days(-1))
    assert service.summary(db, user, NOW)["pending_follow_ups"] == 2
    add(db, user, "job", status="applied", follow_up_date=days(8))
    add(db, user, "contact", next_follow_up_at=days(8))
    assert service.summary(db, user, NOW)["pending_follow_ups"] == 2
    add(db, user, "job", status="applied", follow_up_date=days(7))
    assert service.summary(db, user, NOW)["pending_follow_ups"] == 3


def test_monthly_excludes_records_without_application_date(db):
    user = make_user(db)
    add(db, user, "job", application_date=date(2026, 11, 1))
    add(db, user, "job", application_date=date(2026, 11, 30))
    add(db, user, "job", application_date=date(2025, 12, 1))
    add(db, user, "job", application_date=date(2025, 11, 30))  # before the window
    add(db, user, "job", application_date=date(2026, 12, 1))  # after the window
    add(db, user, "job", application_date=None)
    add(db, user, "research", application_date=date(2026, 3, 15))
    add(db, user, "research", application_date=None)

    monthly = {m["month"]: m for m in service.analytics(db, user, NOW)["monthly"]}
    assert len(monthly) == 12
    assert monthly["2026-11"]["jobs"] == 2
    assert monthly["2025-12"]["jobs"] == 1
    assert monthly["2026-03"]["research"] == 1
    assert sum(m["jobs"] for m in monthly.values()) == 3
    assert sum(m["research"] for m in monthly.values()) == 1


def test_analytics_status_counts(db):
    user = make_user(db)
    add(db, user, "job", status="applied")
    add(db, user, "job", status="applied")
    add(db, user, "job", status="offer")
    add(db, user, "research", status="accepted")

    analytics = service.analytics(db, user, NOW)
    jobs = {s["status"]: s["count"] for s in analytics["job_status"]}
    research = {s["status"]: s["count"] for s in analytics["research_status"]}
    assert jobs["applied"] == 2 and jobs["offer"] == 1 and jobs["wishlist"] == 0
    assert research["accepted"] == 1 and research["discovered"] == 0


def test_dashboard_excludes_other_users_records(db):
    ana = make_user(db)
    bob = make_user(db, "bob@x.com")
    add(db, bob, "job", status="applied", deadline=days(1), follow_up_date=days(1),
        application_date=date(2026, 11, 2), interview_at=NOW + timedelta(days=1))  # fmt: skip
    add(db, bob, "research", status="accepted", deadline=days(1), application_date=days(-1))
    add(db, bob, "reminder", due_at=NOW + timedelta(days=1))
    add(db, bob, "contact", next_follow_up_at=days(1))
    db.add(ActivityLog(user_id=bob.id, entity_type="job", entity_id=uuid.uuid4(), action="x"))
    db.commit()

    assert service.summary(db, ana, NOW) == dict.fromkeys(SUMMARY_KEYS, 0)
    assert service.upcoming_deadlines(db, ana, NOW) == []
    assert service.recent_activities(db, ana) == []
    analytics = service.analytics(db, ana, NOW)
    assert all(m["jobs"] == 0 and m["research"] == 0 for m in analytics["monthly"])
    assert all(s["count"] == 0 for s in analytics["job_status"] + analytics["research_status"])
    assert all(v == 0 for v in analytics["funnel"].values())
    assert analytics["interviews"]["total"] == 0
    assert analytics["interviews"]["average_rating"] is None
    assert analytics["job_sources"] == []
    assert service.summary(db, bob, NOW)["total_jobs"] == 1


def test_non_utc_now_uses_the_utc_date(db):
    user = make_user(db)
    add(db, user, "job", deadline=days(0))
    # 2026-11-07 01:00 in UTC+10 is still 2026-11-06 in UTC, so the deadline is today.
    local = datetime(2026, 11, 6, 15, 0, tzinfo=UTC).astimezone(timezone(timedelta(hours=10)))
    assert local.date() != TODAY
    assert service.summary(db, user, local)["upcoming_deadlines"] == 1


def test_recent_activities_newest_first_and_limited(db):
    user = make_user(db)
    entity = uuid.uuid4()
    for i in range(12):
        db.add(
            ActivityLog(
                user_id=user.id,
                entity_type="job",
                entity_id=entity,
                action=f"a{i}",
                created_at=NOW + timedelta(minutes=i),
            )
        )
    db.commit()
    rows = service.recent_activities(db, user)
    assert [r.action for r in rows] == [f"a{i}" for i in range(11, 1, -1)]


@pytest.fixture
def ana(client: TestClient) -> TestClient:
    register_user(client)
    return client


def test_endpoints_require_login(client):
    for path in ("summary", "upcoming-deadlines", "recent-activities", "analytics"):
        r = client.get(f"{DASHBOARD}/{path}")
        assert r.status_code == 401, path
        assert r.json()["error"]["code"] == "unauthorized"


def test_endpoints_shape_for_a_new_account(ana):
    summary = ana.get(f"{DASHBOARD}/summary")
    assert summary.status_code == 200
    assert summary.json() == dict.fromkeys(SUMMARY_KEYS, 0)
    assert ana.get(f"{DASHBOARD}/upcoming-deadlines").json() == []
    assert ana.get(f"{DASHBOARD}/recent-activities").json() == []
    analytics = ana.get(f"{DASHBOARD}/analytics").json()
    assert set(analytics) == {
        "job_status",
        "research_status",
        "monthly",
        "funnel",
        "interviews",
        "job_sources",
    }
    assert len(analytics["monthly"]) == 12


def test_endpoints_reflect_created_records(ana):
    due = (datetime.now(UTC).date() + timedelta(days=2)).isoformat()
    r = ana.post(
        "/api/v1/jobs",
        json={"company_name": "Acme", "position_title": "Dev", "deadline": due,
              "status": "applied", "application_date": datetime.now(UTC).date().isoformat()},
    )  # fmt: skip
    assert r.status_code == 201, r.text

    assert ana.get(f"{DASHBOARD}/summary").json()["upcoming_deadlines"] == 1
    items = ana.get(f"{DASHBOARD}/upcoming-deadlines").json()
    assert [(i["kind"], i["due"], i["title"]) for i in items] == [
        ("job_deadline", due, "Dev at Acme")
    ]
    assert set(items[0]) == {
        "kind", "id", "title", "due", "related_type", "related_id", "project_id", "project_title",
    }  # fmt: skip
    assert ana.get(f"{DASHBOARD}/recent-activities").json()[0]["entity_type"] == "job"
    assert ana.get(f"{DASHBOARD}/analytics").json()["monthly"][-1]["jobs"] == 1


def _job_due(client, deadline: date) -> None:
    r = client.post(
        "/api/v1/jobs",
        json={"company_name": "Acme", "position_title": "Dev", "deadline": deadline.isoformat(),
              "status": "applied"},
    )  # fmt: skip
    assert r.status_code == 201, r.text


def test_deadline_on_the_clients_today_counts_after_utc_has_moved_on(ana):
    # A browser west of UTC: its local date is the day before the UTC date.
    utc_today = datetime.now(UTC).date()
    client_today = utc_today - timedelta(days=1)
    _job_due(ana, client_today)

    assert ana.get(f"{DASHBOARD}/summary").json()["upcoming_deadlines"] == 0
    with_today = {"today": client_today.isoformat()}
    assert ana.get(f"{DASHBOARD}/summary", params=with_today).json()["upcoming_deadlines"] == 1
    items = ana.get(f"{DASHBOARD}/upcoming-deadlines", params=with_today).json()
    assert [i["due"] for i in items] == [client_today.isoformat()]


def test_today_one_day_ahead_of_utc_is_accepted_and_shifts_the_window(ana):
    utc_today = datetime.now(UTC).date()
    _job_due(ana, utc_today)  # due today in UTC, already past for a client east of UTC
    east = {"today": (utc_today + timedelta(days=1)).isoformat()}
    assert ana.get(f"{DASHBOARD}/summary", params=east).json()["upcoming_deadlines"] == 0
    assert ana.get(f"{DASHBOARD}/upcoming-deadlines", params=east).json() == []


@pytest.mark.parametrize("path", ["summary", "upcoming-deadlines"])
@pytest.mark.parametrize("offset", [-2, 2, 400])
def test_today_more_than_a_day_from_utc_returns_422(ana, path, offset):
    bad = (datetime.now(UTC).date() + timedelta(days=offset)).isoformat()
    r = ana.get(f"{DASHBOARD}/{path}", params={"today": bad})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"
    assert r.json()["error"]["details"][0]["loc"] == ["query", "today"]


def test_today_that_is_not_a_date_returns_422(ana):
    r = ana.get(f"{DASHBOARD}/summary", params={"today": "tomorrow"})
    assert r.status_code == 422


def test_summary_counts_research_with_future_non_cancelled_rounds(db):
    from app.modules.interviews.models import InterviewOutcome, JobInterview

    user = make_user(db)
    active = add(db, user, "research")
    cancelled_only = add(db, user, "research")
    past_only = add(db, user, "research")
    db.add_all(
        [
            JobInterview(
                user_id=user.id,
                research_id=active.id,
                title="R1",
                scheduled_at=NOW + timedelta(hours=3),
            ),
            JobInterview(
                user_id=user.id,
                research_id=active.id,
                title="R2",
                scheduled_at=NOW + timedelta(days=5),
            ),
            JobInterview(
                user_id=user.id,
                research_id=cancelled_only.id,
                title="Cancelled",
                scheduled_at=NOW + timedelta(days=2),
                outcome=InterviewOutcome.cancelled,
            ),
            JobInterview(
                user_id=user.id,
                research_id=past_only.id,
                title="Past",
                scheduled_at=NOW - timedelta(hours=1),
            ),
        ]
    )
    db.commit()
    assert service.summary(db, user, NOW)["interviews_scheduled"] == 1


def test_summary_interviews_skip_closed_jobs_and_research(db):
    """Like the digest and calendar, rounds on closed items are not 'scheduled'."""
    from app.modules.interviews.models import JobInterview

    user = make_user(db)
    soon = NOW + timedelta(days=2)
    open_job = add(db, user, "job", status=JobStatus.interview)
    open_research = add(db, user, "research", status=ResearchStatus.interview)
    closed = [
        add(db, user, "job", status=JobStatus.rejected),
        add(db, user, "job", status=JobStatus.withdrawn),
    ]
    closed_research = [
        add(db, user, "research", status=ResearchStatus.rejected),
        add(db, user, "research", status=ResearchStatus.archived),
    ]
    for job in [open_job, *closed]:
        db.add(JobInterview(user_id=user.id, job_id=job.id, title="R", scheduled_at=soon))
    for res in [open_research, *closed_research]:
        db.add(JobInterview(user_id=user.id, research_id=res.id, title="R", scheduled_at=soon))
    # The legacy single interview_at field follows the same rule.
    add(db, user, "job", status=JobStatus.rejected, interview_at=soon)
    db.commit()

    assert service.summary(db, user, NOW)["interviews_scheduled"] == 2


def test_analytics_funnel_monotonicity_and_interview_round_promotion(db):
    user = make_user(db)
    other = make_user(db, "bob@x.com")

    # Jobs across every status:
    # wishlist without round -> total only
    add(db, user, "job", status=JobStatus.wishlist)
    # preparing with cancelled round only -> total only (cancelled rounds do not count)
    prep_cancelled = add(db, user, "job", status=JobStatus.preparing)
    db.add(
        JobInterview(
            user_id=user.id,
            job_id=prep_cancelled.id,
            title="Cancelled",
            outcome=InterviewOutcome.cancelled,
        )
    )
    # withdrawn WITH non-cancelled round -> promoted into both applied and interviewing!
    withdrawn_with_round = add(db, user, "job", status=JobStatus.withdrawn)
    db.add(
        JobInterview(
            user_id=user.id,
            job_id=withdrawn_with_round.id,
            title="Phone screen",
            outcome=InterviewOutcome.passed,
        )
    )
    # applied, assessment -> applied (2)
    add(db, user, "job", status=JobStatus.applied)
    add(db, user, "job", status=JobStatus.assessment)
    # rejected after applying (application date set) -> applied
    add(db, user, "job", status=JobStatus.rejected, application_date=date(2026, 10, 1))
    # rejected straight from the wishlist (no date, no round) -> total only
    add(db, user, "job", status=JobStatus.rejected)
    # interview -> applied + interviewing
    add(db, user, "job", status=JobStatus.interview)
    # offer -> applied + interviewing + offers
    add(db, user, "job", status=JobStatus.offer)

    # Research across statuses:
    add(db, user, "research", status=ResearchStatus.discovered)
    archived_cancelled = add(db, user, "research", status=ResearchStatus.archived)
    db.add(
        JobInterview(
            user_id=user.id,
            research_id=archived_cancelled.id,
            title="Cancelled",
            outcome=InterviewOutcome.cancelled,
        )
    )
    interested_with_round = add(db, user, "research", status=ResearchStatus.interested)
    db.add(
        JobInterview(
            user_id=user.id,
            research_id=interested_with_round.id,
            title="PI chat",
            outcome=InterviewOutcome.pending,
        )
    )
    add(db, user, "research", status=ResearchStatus.applied)
    add(db, user, "research", status=ResearchStatus.rejected, application_date=date(2026, 10, 1))
    add(db, user, "research", status=ResearchStatus.rejected)  # never applied: total only
    add(db, user, "research", status=ResearchStatus.interview)
    add(db, user, "research", status=ResearchStatus.accepted)

    # Noise for another user must not affect counts.
    other_job = add(db, other, "job", status=JobStatus.offer)
    db.add(JobInterview(user_id=other.id, job_id=other_job.id, title="Other"))
    db.commit()

    funnel = service.analytics(db, user, NOW)["funnel"]
    assert funnel == {
        "jobs_total": 9,
        "jobs_applied": 6,
        "jobs_interviewing": 3,
        "jobs_offers": 1,
        "research_total": 8,
        "research_applied": 5,
        "research_interviewing": 3,
        "research_accepted": 1,
    }
    assert (
        funnel["jobs_total"]
        >= funnel["jobs_applied"]
        >= funnel["jobs_interviewing"]
        >= funnel["jobs_offers"]
    )
    assert (
        funnel["research_total"]
        >= funnel["research_applied"]
        >= funnel["research_interviewing"]
        >= funnel["research_accepted"]
    )


def test_analytics_interviews_breakdown_rating_and_type_order(db):
    user = make_user(db)
    other = make_user(db, "bob@x.com")
    job = add(db, user, "job", status=JobStatus.interview)
    study = add(db, user, "research", status=ResearchStatus.interview)
    other_job = add(db, other, "job", status=JobStatus.interview)

    db.add_all(
        [
            # Upcoming pending (scheduled_at == NOW counts as >= NOW)
            JobInterview(
                user_id=user.id,
                job_id=job.id,
                title="Exact now",
                interview_type=InterviewType.technical,
                outcome=InterviewOutcome.pending,
                scheduled_at=NOW,
            ),
            # Past pending (not upcoming)
            JobInterview(
                user_id=user.id,
                job_id=job.id,
                title="Past pending",
                interview_type=InterviewType.technical,
                outcome=InterviewOutcome.pending,
                scheduled_at=NOW - timedelta(minutes=1),
            ),
            # Undated pending (not upcoming)
            JobInterview(
                user_id=user.id,
                research_id=study.id,
                title="Undated pending",
                interview_type=InterviewType.video,
                outcome=InterviewOutcome.pending,
                scheduled_at=None,
            ),
            # Passed (rated 5 and 4)
            JobInterview(
                user_id=user.id,
                job_id=job.id,
                title="Screen",
                interview_type=InterviewType.phone_screen,
                outcome=InterviewOutcome.passed,
                scheduled_at=NOW + timedelta(days=2),  # future but passed -> not upcoming
                rating=5,
            ),
            JobInterview(
                user_id=user.id,
                research_id=study.id,
                title="Panel",
                interview_type=InterviewType.panel,
                outcome=InterviewOutcome.passed,
                rating=4,
            ),
            # Not passed (rated 4) -> avg of (5, 4, 4) = 4.333... -> 4.33
            JobInterview(
                user_id=user.id,
                job_id=job.id,
                title="Onsite",
                interview_type=InterviewType.onsite,
                outcome=InterviewOutcome.not_passed,
                rating=4,
            ),
            # Cancelled, with a stale rating left on it: excluded from the average
            JobInterview(
                user_id=user.id,
                job_id=job.id,
                title="Cancelled",
                interview_type=InterviewType.other,
                outcome=InterviewOutcome.cancelled,
                scheduled_at=NOW + timedelta(days=3),
                rating=1,
            ),
            # Other user's interview (must be excluded)
            JobInterview(
                user_id=other.id,
                job_id=other_job.id,
                title="Other",
                interview_type=InterviewType.behavioral,
                outcome=InterviewOutcome.passed,
                rating=1,
            ),
        ]
    )
    db.commit()

    iv = service.analytics(db, user, NOW)["interviews"]
    assert iv["total"] == 7
    assert iv["upcoming"] == 1
    assert iv["passed"] == 2
    assert iv["not_passed"] == 1
    assert iv["pending"] == 3
    assert iv["cancelled"] == 1
    assert iv["average_rating"] == 4.33
    assert [entry["status"] for entry in iv["by_type"]] == [t.value for t in InterviewType]
    by_type = {entry["status"]: entry["count"] for entry in iv["by_type"]}
    assert by_type["technical"] == 2
    assert by_type["video"] == 1
    assert by_type["phone_screen"] == 1
    assert by_type["panel"] == 1
    assert by_type["onsite"] == 1
    assert by_type["other"] == 1
    assert by_type["behavioral"] == 0


def test_analytics_job_sources_grouping_ordering_and_isolation(db):
    user = make_user(db)
    other = make_user(db, "bob@x.com")

    # referral: 3 jobs (1 offer, 1 applied with non-cancelled interview round, 1 rejected)
    add(db, user, "job", source=JobSource.referral, status=JobStatus.offer)
    ref_round = add(db, user, "job", source=JobSource.referral, status=JobStatus.applied)
    db.add(
        JobInterview(
            user_id=user.id,
            job_id=ref_round.id,
            title="Round 1",
            outcome=InterviewOutcome.pending,
        )
    )
    add(db, user, "job", source=JobSource.referral, status=JobStatus.rejected)

    # company_website & linkedin: tie at 2 each -> ordered alphabetically.
    add(db, user, "job", source=JobSource.company_website, status=JobStatus.interview)
    add(db, user, "job", source=JobSource.company_website, status=JobStatus.wishlist)
    add(db, user, "job", source=JobSource.linkedin, status=JobStatus.applied)
    add(db, user, "job", source=JobSource.linkedin, status=JobStatus.preparing)

    # source IS NULL must be excluded.
    add(db, user, "job", source=None, status=JobStatus.offer)
    # Other user's jobs must be excluded.
    add(db, other, "job", source=JobSource.recruiter, status=JobStatus.offer)
    db.commit()

    sources = service.analytics(db, user, NOW)["job_sources"]
    assert sources == [
        {"source": "referral", "total": 3, "interviewing": 2, "offers": 1},
        {"source": "company_website", "total": 2, "interviewing": 1, "offers": 0},
        {"source": "linkedin", "total": 2, "interviewing": 0, "offers": 0},
    ]
