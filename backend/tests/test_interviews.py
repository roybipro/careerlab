from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.lists import ListParams
from app.modules.auth.models import User
from app.modules.interviews import service as interviews_service
from app.modules.interviews.models import JobInterview
from app.modules.interviews.schemas import InterviewFilters, InterviewView
from tests.conftest import engine as test_engine
from tests.conftest import register_user

API = "/api/v1"


@pytest.fixture
def ana(client: TestClient) -> TestClient:
    register_user(client)
    return client


def make_job(c: TestClient, **fields) -> dict:
    r = c.post(f"{API}/jobs", json={"company_name": "Acme", "position_title": "Engineer", **fields})
    assert r.status_code == 201, r.text
    return r.json()


def make_research(c: TestClient, **fields) -> dict:
    r = c.post(f"{API}/research", json={"title": "Vision RA", "organization": "ETH", **fields})
    assert r.status_code == 201, r.text
    return r.json()


def rounds(job_id: str) -> str:
    return f"{API}/jobs/{job_id}/interviews"


def research_rounds(research_id: str) -> str:
    return f"{API}/research/{research_id}/interviews"


def at(**delta) -> str:
    return (datetime.now(UTC) + timedelta(**delta)).isoformat()


def test_create_defaults_and_list_order(ana):
    job = make_job(ana)
    later = ana.post(rounds(job["id"]), json={"title": "Onsite", "scheduled_at": at(days=9)})
    undated = ana.post(rounds(job["id"]), json={"title": "Take-home"})
    sooner = ana.post(rounds(job["id"]), json={"title": "Screen", "scheduled_at": at(days=2)})
    assert later.status_code == undated.status_code == sooner.status_code == 201
    body = undated.json()
    assert body["job_id"] == job["id"] and body["research_id"] is None
    assert body["interview_type"] == "other" and body["outcome"] == "pending"
    assert body["thank_you_sent"] is False and body["rating"] is None
    titles = [r["title"] for r in ana.get(rounds(job["id"])).json()]
    assert titles == ["Screen", "Onsite", "Take-home"]


def test_research_crud_defaults_and_list_order(ana):
    res = make_research(ana)
    later = ana.post(
        research_rounds(res["id"]), json={"title": "Lab panel", "scheduled_at": at(days=8)}
    )
    undated = ana.post(research_rounds(res["id"]), json={"title": "Paper talk"})
    sooner = ana.post(
        research_rounds(res["id"]), json={"title": "PI intro", "scheduled_at": at(days=2)}
    )
    assert later.status_code == undated.status_code == sooner.status_code == 201
    body = undated.json()
    assert body["research_id"] == res["id"] and body["job_id"] is None
    assert body["interview_type"] == "other" and body["outcome"] == "pending"
    titles = [r["title"] for r in ana.get(research_rounds(res["id"])).json()]
    assert titles == ["PI intro", "Lab panel", "Paper talk"]

    url = f"{research_rounds(res['id'])}/{body['id']}"
    patched = ana.patch(
        url,
        json={
            "outcome": "passed",
            "rating": 5,
            "thank_you_sent": True,
            "questions": "Explain transformer attention complexity",
        },
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["outcome"] == "passed" and patched.json()["rating"] == 5
    assert ana.delete(url).status_code == 204
    assert [r["title"] for r in ana.get(research_rounds(res["id"])).json()] == [
        "PI intro",
        "Lab panel",
    ]


def test_update_and_clear_fields(ana):
    job = make_job(ana)
    r = ana.post(
        rounds(job["id"]),
        json={
            "title": "Tech",
            "interview_type": "technical",
            "duration_minutes": 60,
            "location": "https://meet.example/x",
            "interviewers": "Dana (EM)",
        },
    ).json()
    url = f"{rounds(job['id'])}/{r['id']}"
    patched = ana.patch(
        url,
        json={"outcome": "passed", "rating": 4, "thank_you_sent": True, "questions": "LRU cache"},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["outcome"] == "passed" and patched.json()["rating"] == 4
    cleared = ana.patch(url, json={"location": None, "rating": None}).json()
    assert cleared["location"] is None and cleared["rating"] is None
    assert cleared["interviewers"] == "Dana (EM)"


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"title": "  "},
        {"title": "x", "interview_type": "nope"},
        {"title": "x", "outcome": "maybe"},
        {"title": "x", "rating": 0},
        {"title": "x", "rating": 6},
        {"title": "x", "duration_minutes": 2},
        {"title": "x", "scheduled_at": "2026-12-01T10:00:00"},  # no time zone
        {"title": "x", "location": "a" * 501},
    ],
)
def test_validation(ana, body):
    job = make_job(ana)
    res = make_research(ana)
    assert ana.post(rounds(job["id"]), json=body).status_code == 422
    assert ana.post(research_rounds(res["id"]), json=body).status_code == 422


def test_required_fields_cannot_be_nulled(ana):
    job = make_job(ana)
    r = ana.post(rounds(job["id"]), json={"title": "x"}).json()
    url = f"{rounds(job['id'])}/{r['id']}"
    for field in ("title", "interview_type", "outcome", "thank_you_sent"):
        res = ana.patch(url, json={field: None})
        assert res.status_code == 422, field
        assert res.json()["error"]["details"][0]["loc"] == ["body", field]


def test_blank_optional_strings_normalize_to_none(ana):
    job = make_job(ana)
    created = ana.post(
        rounds(job["id"]),
        json={
            "title": "Screen",
            "location": "   ",
            "interviewers": "",
            "questions": " \n\t ",
            "notes": "",
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    for field in ("location", "interviewers", "questions", "notes"):
        assert body[field] is None, field

    url = f"{rounds(job['id'])}/{body['id']}"
    filled = ana.patch(
        url,
        json={"location": "  Room 4  ", "interviewers": "Dana", "questions": "Q1", "notes": "N1"},
    ).json()
    assert filled["location"] == "Room 4" and filled["notes"] == "N1"
    cleared = ana.patch(
        url,
        json={"location": "   ", "interviewers": "", "questions": "  ", "notes": "\n\t"},
    ).json()
    for field in ("location", "interviewers", "questions", "notes"):
        assert cleared[field] is None, field


def test_scheduling_logs_activity_for_job_and_research(ana):
    job = make_job(ana)
    ana.post(rounds(job["id"]), json={"title": "Screen", "scheduled_at": at(days=3)})
    job_activity = ana.get(
        f"{API}/activity", params={"entity_type": "job", "entity_id": job["id"]}
    ).json()["items"]
    scheduled_job = [a for a in job_activity if a["action"] == "interview_scheduled"]
    assert len(scheduled_job) == 1
    assert scheduled_job[0]["metadata"]["label"] == "Engineer at Acme"
    assert scheduled_job[0]["metadata"]["round"] == "Screen"

    res = make_research(ana)
    when = at(days=4)
    ana.post(research_rounds(res["id"]), json={"title": "PI Call", "scheduled_at": when})
    res_activity = ana.get(
        f"{API}/activity", params={"entity_type": "research", "entity_id": res["id"]}
    ).json()["items"]
    scheduled_res = [a for a in res_activity if a["action"] == "interview_scheduled"]
    assert len(scheduled_res) == 1
    assert scheduled_res[0]["metadata"]["label"] == "Vision RA (ETH)"
    assert scheduled_res[0]["metadata"]["round"] == "PI Call"
    assert "interview_at" in scheduled_res[0]["metadata"]


def test_cancelled_round_does_not_log_interview_scheduled(ana):
    for make_parent, url_fn, kind in (
        (make_job, rounds, "job"),
        (make_research, research_rounds, "research"),
    ):
        parent = make_parent(ana)
        r1 = ana.post(
            url_fn(parent["id"]),
            json={"title": "Screen", "scheduled_at": at(days=3), "outcome": "cancelled"},
        )
        assert r1.status_code == 201, r1.text
        r2 = ana.post(url_fn(parent["id"]), json={"title": "Onsite"}).json()
        patched = ana.patch(
            f"{url_fn(parent['id'])}/{r2['id']}",
            json={"scheduled_at": at(days=5), "outcome": "cancelled"},
        )
        assert patched.status_code == 200, patched.text
        activity = ana.get(
            f"{API}/activity", params={"entity_type": kind, "entity_id": parent["id"]}
        ).json()["items"]
        assert not any(a["action"] == "interview_scheduled" for a in activity)


def test_reviving_cancelled_round_logs_interview_scheduled(ana):
    job = make_job(ana)
    created = ana.post(
        rounds(job["id"]),
        json={"title": "Onsite", "scheduled_at": at(days=3), "outcome": "cancelled"},
    ).json()
    revived = ana.patch(f"{rounds(job['id'])}/{created['id']}", json={"outcome": "pending"})
    assert revived.status_code == 200, revived.text
    activity = ana.get(
        f"{API}/activity", params={"entity_type": "job", "entity_id": job["id"]}
    ).json()["items"]
    assert [a["metadata"]["round"] for a in activity if a["action"] == "interview_scheduled"] == [
        "Onsite"
    ]


def test_parent_updated_at_bumps_on_create_real_update_and_delete(ana, db: Session):
    from sqlalchemy import update

    from app.modules.research.models import ResearchOpportunity

    res = make_research(ana)
    old_ts = datetime(2025, 1, 1, tzinfo=UTC)

    def rewind() -> None:
        db.execute(
            update(ResearchOpportunity)
            .where(ResearchOpportunity.id == res["id"])
            .values(updated_at=old_ts)
        )
        db.commit()
        db.expire_all()

    rewind()
    created = ana.post(research_rounds(res["id"]), json={"title": "Round 1"}).json()
    after_create = datetime.fromisoformat(
        ana.get(f"{API}/research/{res['id']}").json()["updated_at"]
    )
    assert after_create > old_ts

    # No-op PATCH does not bump parent.updated_at.
    rewind()
    ana.patch(f"{research_rounds(res['id'])}/{created['id']}", json={"title": "Round 1"})
    after_noop = datetime.fromisoformat(ana.get(f"{API}/research/{res['id']}").json()["updated_at"])
    assert after_noop == old_ts

    # Real PATCH bumps parent.updated_at.
    ana.patch(f"{research_rounds(res['id'])}/{created['id']}", json={"title": "Round 1 edited"})
    after_edit = datetime.fromisoformat(ana.get(f"{API}/research/{res['id']}").json()["updated_at"])
    assert after_edit > old_ts

    # DELETE bumps parent.updated_at.
    rewind()
    assert ana.delete(f"{research_rounds(res['id'])}/{created['id']}").status_code == 204
    after_delete = datetime.fromisoformat(
        ana.get(f"{API}/research/{res['id']}").json()["updated_at"]
    )
    assert after_delete > old_ts


def test_cap_100_rounds_per_parent(ana, db: Session):
    user = db.scalar(select(User))
    assert user is not None
    job = make_job(ana)
    res = make_research(ana)

    db.add_all([JobInterview(user_id=user.id, job_id=job["id"], title=f"J{i}") for i in range(100)])
    db.add_all(
        [JobInterview(user_id=user.id, research_id=res["id"], title=f"R{i}") for i in range(100)]
    )
    db.commit()

    rj = ana.post(rounds(job["id"]), json={"title": "101st"})
    assert rj.status_code == 422
    assert rj.json()["error"]["code"] == "too_many"

    rr = ana.post(research_rounds(res["id"]), json={"title": "101st"})
    assert rr.status_code == 422
    assert rr.json()["error"]["code"] == "too_many"


def test_parent_xor_check_constraint(ana, db: Session):
    user = db.scalar(select(User))
    assert user is not None
    job = make_job(ana)
    res = make_research(ana)

    db.add(JobInterview(user_id=user.id, job_id=None, research_id=None, title="Orphan"))
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()

    db.add(JobInterview(user_id=user.id, job_id=job["id"], research_id=res["id"], title="Both"))
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


def test_dashboard_summary_counts_future_interview_rounds(ana):
    job = make_job(ana)
    res = make_research(ana)
    assert ana.get(f"{API}/dashboard/summary").json()["interviews_scheduled"] == 0
    ana.post(
        rounds(job["id"]),
        json={"title": "Cancelled", "scheduled_at": at(days=2), "outcome": "cancelled"},
    )
    ana.post(rounds(job["id"]), json={"title": "Past", "scheduled_at": at(days=-2)})
    ana.post(
        research_rounds(res["id"]),
        json={"title": "Cancelled", "scheduled_at": at(days=2), "outcome": "cancelled"},
    )
    ana.post(research_rounds(res["id"]), json={"title": "Past", "scheduled_at": at(days=-2)})
    assert ana.get(f"{API}/dashboard/summary").json()["interviews_scheduled"] == 0

    ana.post(rounds(job["id"]), json={"title": "Screen", "scheduled_at": at(days=3)})
    ana.post(rounds(job["id"]), json={"title": "Onsite", "scheduled_at": at(days=7)})
    assert ana.get(f"{API}/dashboard/summary").json()["interviews_scheduled"] == 1

    ana.post(research_rounds(res["id"]), json={"title": "PI call", "scheduled_at": at(days=4)})
    ana.post(research_rounds(res["id"]), json={"title": "Lab talk", "scheduled_at": at(days=9)})
    assert ana.get(f"{API}/dashboard/summary").json()["interviews_scheduled"] == 2


def test_isolation_wrong_parent_and_wrong_kind(ana, second_client):
    job = make_job(ana)
    other_job = make_job(ana, company_name="Other")
    res = make_research(ana)
    other_res = make_research(ana, organization="MIT")

    jr = ana.post(rounds(job["id"]), json={"title": "Job Screen"}).json()
    rr = ana.post(research_rounds(res["id"]), json={"title": "Lab Screen"}).json()
    j_url = f"{rounds(job['id'])}/{jr['id']}"
    r_url = f"{research_rounds(res['id'])}/{rr['id']}"

    # Cross-user isolation on job & research rounds and hub.
    for url, collection in ((j_url, rounds(job["id"])), (r_url, research_rounds(res["id"]))):
        assert second_client.get(collection).status_code == 404
        assert second_client.post(collection, json={"title": "x"}).status_code == 404
        assert second_client.patch(url, json={"title": "Hacked"}).status_code == 404
        assert second_client.delete(url).status_code == 404
    assert second_client.get(f"{API}/interviews").json()["items"] == []

    # Same-kind wrong parent -> 404.
    assert (
        ana.patch(f"{rounds(other_job['id'])}/{jr['id']}", json={"title": "y"}).status_code == 404
    )
    assert ana.delete(f"{rounds(other_job['id'])}/{jr['id']}").status_code == 404
    assert (
        ana.patch(f"{research_rounds(other_res['id'])}/{rr['id']}", json={"title": "y"}).status_code
        == 404
    )
    assert ana.delete(f"{research_rounds(other_res['id'])}/{rr['id']}").status_code == 404

    # Cross-kind -> 404 (job round under research route and vice versa).
    assert (
        ana.patch(f"{research_rounds(res['id'])}/{jr['id']}", json={"title": "y"}).status_code
        == 404
    )
    assert ana.delete(f"{research_rounds(res['id'])}/{jr['id']}").status_code == 404
    assert ana.patch(f"{rounds(job['id'])}/{rr['id']}", json={"title": "y"}).status_code == 404
    assert ana.delete(f"{rounds(job['id'])}/{rr['id']}").status_code == 404

    assert ana.get(rounds(job["id"])).json()[0]["title"] == "Job Screen"
    assert ana.get(research_rounds(res["id"])).json()[0]["title"] == "Lab Screen"


def _delete_round_after_load(monkeypatch: pytest.MonkeyPatch) -> None:
    """Simulate a concurrent request deleting the round right after this one loaded it."""
    original = interviews_service._get_round

    def racing_get_round(*args, **kwargs):
        interview = original(*args, **kwargs)
        with test_engine.begin() as conn:
            conn.execute(sa_delete(JobInterview).where(JobInterview.id == interview.id))
        return interview

    monkeypatch.setattr(interviews_service, "_get_round", racing_get_round)


def test_delete_racing_another_delete_is_idempotent(ana, monkeypatch):
    job = make_job(ana)
    res = make_research(ana)
    jr = ana.post(rounds(job["id"]), json={"title": "Screen"}).json()
    rr = ana.post(research_rounds(res["id"]), json={"title": "Lab chat"}).json()
    _delete_round_after_load(monkeypatch)
    assert ana.delete(f"{rounds(job['id'])}/{jr['id']}").status_code == 204
    assert ana.delete(f"{research_rounds(res['id'])}/{rr['id']}").status_code == 204
    assert ana.get(rounds(job["id"])).json() == []
    monkeypatch.undo()
    # A round that never existed (or is already gone) is still a 404.
    assert ana.delete(f"{rounds(job['id'])}/{jr['id']}").status_code == 404


def test_update_racing_a_delete_is_404(ana, monkeypatch):
    job = make_job(ana)
    jr = ana.post(rounds(job["id"]), json={"title": "Screen"}).json()
    _delete_round_after_load(monkeypatch)
    r = ana.patch(f"{rounds(job['id'])}/{jr['id']}", json={"title": "Renamed"})
    assert r.status_code == 404


def test_delete_round_and_parent_cascade(ana, db: Session):
    job = make_job(ana)
    a = ana.post(rounds(job["id"]), json={"title": "A"}).json()
    ana.post(rounds(job["id"]), json={"title": "B"})
    assert ana.delete(f"{rounds(job['id'])}/{a['id']}").status_code == 204
    assert [r["title"] for r in ana.get(rounds(job["id"])).json()] == ["B"]
    assert ana.delete(f"{API}/jobs/{job['id']}").status_code == 204
    assert db.scalar(select(func.count()).select_from(JobInterview)) == 0

    r1 = make_research(ana)
    r2 = make_research(ana, title="NLP PhD", organization="Oxford")
    ana.post(research_rounds(r1["id"]), json={"title": "R1"})
    ana.post(research_rounds(r2["id"]), json={"title": "R2"})
    assert db.scalar(select(func.count()).select_from(JobInterview)) == 2
    assert ana.delete(f"{API}/research/{r1['id']}").status_code == 204
    assert db.scalar(select(func.count()).select_from(JobInterview)) == 1
    assert ana.post(f"{API}/research/bulk-delete", json={"ids": [r2["id"]]}).status_code == 204
    assert db.scalar(select(func.count()).select_from(JobInterview)) == 0


def test_rounds_in_calendar_feed(ana, app):
    job = make_job(ana)
    res = make_research(ana, title="Vision RA", organization="ETH")
    ana.post(
        rounds(job["id"]),
        json={
            "title": "Onsite",
            "scheduled_at": at(days=4),
            "duration_minutes": 90,
            "location": "HQ",
        },
    )
    ana.post(
        rounds(job["id"]),
        json={"title": "Dropped", "scheduled_at": at(days=5), "outcome": "cancelled"},
    )
    ana.post(
        research_rounds(res["id"]),
        json={
            "title": "Lab chat",
            "scheduled_at": at(days=6),
            "duration_minutes": 45,
            "location": "https://meet.example/eth",
        },
    )
    path = ana.post(f"{API}/calendar/feed").json()["path"]
    with TestClient(app) as anon:
        ics = anon.get(path).text.replace("\r\n ", "")
    assert "SUMMARY:Interview: Onsite (Acme: Engineer)" in ics
    assert "SUMMARY:Interview: Lab chat (ETH: Vision RA)" in ics
    assert "DESCRIPTION:HQ" in ics
    assert "Dropped" not in ics


# ---- Unified Interview Hub (/api/v1/interviews) ----------------------------------------------


def test_hub_parent_metadata_and_views(ana, db: Session):
    now = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
    job = make_job(ana, company_name="Fernwood", position_title="Data Analyst")
    res = make_research(ana, title="ML Fellowship", organization="Ashgrove")

    soon = ana.post(
        rounds(job["id"]),
        json={
            "title": "Soon pending",
            "scheduled_at": (now + timedelta(hours=2)).isoformat(),
            "outcome": "pending",
        },
    ).json()
    later = ana.post(
        research_rounds(res["id"]),
        json={
            "title": "Later pending",
            "scheduled_at": (now + timedelta(days=3)).isoformat(),
            "outcome": "pending",
            "questions": "Derive ELBO",
        },
    ).json()
    future_done = ana.post(
        rounds(job["id"]),
        json={
            "title": "Early passed",
            "scheduled_at": (now + timedelta(days=1)).isoformat(),
            "outcome": "passed",
        },
    ).json()
    past_pending = ana.post(
        research_rounds(res["id"]),
        json={
            "title": "Yesterday pending",
            "scheduled_at": (now - timedelta(days=1)).isoformat(),
            "outcome": "pending",
            "questions": "Why genomics?",
        },
    ).json()
    at_now_pending = ana.post(
        rounds(job["id"]),
        json={"title": "Exactly now pending", "scheduled_at": now.isoformat()},
    ).json()
    undated_pending = ana.post(rounds(job["id"]), json={"title": "Undated pending"}).json()
    undated_passed = ana.post(
        research_rounds(res["id"]), json={"title": "Undated passed", "outcome": "passed"}
    ).json()

    user = db.scalar(select(User))
    assert user is not None

    def view_ids(view: InterviewView) -> list[str]:
        page = interviews_service.list_all_interviews(
            db, user, ListParams(), InterviewFilters(view=view), now=now
        )
        return [str(i.id) for i in page.items]

    # all: default -scheduled_at, NULLS LAST.
    all_page = interviews_service.list_all_interviews(
        db, user, ListParams(), InterviewFilters(view=InterviewView.all), now=now
    )
    assert all_page.total == 7
    assert [str(i.id) for i in all_page.items[:5]] == [
        later["id"],
        future_done["id"],
        soon["id"],
        at_now_pending["id"],
        past_pending["id"],
    ]
    assert {str(i.id) for i in all_page.items[5:]} == {
        undated_pending["id"],
        undated_passed["id"],
    }

    by_id = {str(i.id): i for i in all_page.items}
    job_item = by_id[soon["id"]]
    assert job_item.parent_type == "job"
    assert str(job_item.parent_id) == job["id"]
    assert job_item.parent_title == "Data Analyst at Fernwood"
    assert job_item.parent_subtitle == "Fernwood"

    res_item = by_id[later["id"]]
    assert res_item.parent_type == "research"
    assert str(res_item.parent_id) == res["id"]
    assert res_item.parent_title == "ML Fellowship (Ashgrove)"
    assert res_item.parent_subtitle == "Ashgrove"

    # upcoming: outcome == pending AND scheduled_at > now (matches dashboard/digest/nudges);
    # default sort scheduled_at ASC. A round at exactly now is no longer upcoming...
    upcoming = view_ids(InterviewView.upcoming)
    assert upcoming == [soon["id"], later["id"]]

    # past: (scheduled_at <= now) OR (outcome != pending); default sort -scheduled_at, NULLS LAST.
    # ...so it lands in past: the two views partition dated rounds with no gap or overlap.
    past = view_ids(InterviewView.past)
    assert past == [
        future_done["id"],
        at_now_pending["id"],
        past_pending["id"],
        undated_passed["id"],
    ]

    assert not set(upcoming) & set(past)
    dated = {str(i.id) for i in all_page.items if i.scheduled_at is not None}
    assert dated <= set(upcoming) | set(past)

    # questions: questions IS NOT NULL; default sort -scheduled_at!
    assert view_ids(InterviewView.questions) == [later["id"], past_pending["id"]]


def test_hub_endpoint_default_and_explicit_sorts_nulls_last(ana):
    job = make_job(ana)
    r_low = ana.post(
        rounds(job["id"]),
        json={"title": "Beta", "scheduled_at": at(days=3), "rating": 2},
    ).json()
    r_high = ana.post(
        rounds(job["id"]),
        json={"title": "Alpha", "scheduled_at": at(days=1), "rating": 5},
    ).json()
    r_null = ana.post(rounds(job["id"]), json={"title": "Gamma"}).json()

    # Upcoming via HTTP defaults to scheduled_at ASC.
    up = ana.get(f"{API}/interviews", params={"view": "upcoming"}).json()
    assert [i["id"] for i in up["items"]] == [r_high["id"], r_low["id"]]

    # Explicit rating ASC and DESC both keep NULLS LAST.
    asc_rating = ana.get(f"{API}/interviews", params={"sort": "rating"}).json()
    assert [i["id"] for i in asc_rating["items"]] == [r_low["id"], r_high["id"], r_null["id"]]

    desc_rating = ana.get(f"{API}/interviews", params={"sort": "-rating"}).json()
    assert [i["id"] for i in desc_rating["items"]] == [r_high["id"], r_low["id"], r_null["id"]]

    # Explicit scheduled_at ASC and DESC both keep NULLS LAST.
    asc_sched = ana.get(f"{API}/interviews", params={"sort": "scheduled_at"}).json()
    assert [i["id"] for i in asc_sched["items"]] == [r_high["id"], r_low["id"], r_null["id"]]

    desc_sched = ana.get(f"{API}/interviews", params={"sort": "-scheduled_at"}).json()
    assert [i["id"] for i in desc_sched["items"]] == [r_low["id"], r_high["id"], r_null["id"]]

    # Title sort and invalid sort -> 422.
    by_title = ana.get(f"{API}/interviews", params={"sort": "title"}).json()
    assert [i["title"] for i in by_title["items"]] == ["Alpha", "Beta", "Gamma"]
    assert ana.get(f"{API}/interviews", params={"sort": "created_at"}).status_code == 200
    assert ana.get(f"{API}/interviews", params={"sort": "-updated_at"}).status_code == 200

    bad_sort = ana.get(f"{API}/interviews", params={"sort": "company_name"})
    assert bad_sort.status_code == 422
    assert bad_sort.json()["error"]["code"] == "validation_error"


def test_hub_search_filters_and_pagination(ana):
    job = make_job(ana, company_name="Quillstone", position_title="Backend Intern")
    res = make_research(ana, title="Robotics PhD", organization="Veldmark")

    j1 = ana.post(
        rounds(job["id"]),
        json={
            "title": "System design 100% live",
            "interview_type": "technical",
            "outcome": "passed",
            "rating": 5,
            "interviewers": "Jonas_Ekwall",
            "questions": "Consistent hashing ring",
            "notes": "Discussed WAL replication",
        },
    ).json()
    r1 = ana.post(
        research_rounds(res["id"]),
        json={
            "title": "Committee interview",
            "interview_type": "panel",
            "outcome": "pending",
            "rating": 3,
            "interviewers": "Prof. Anselm",
            "questions": "Kalman filter observability",
            "notes": "Bring slides",
        },
    ).json()

    def search(q: str) -> list[str]:
        res_json = ana.get(f"{API}/interviews", params={"q": q}).json()
        return [i["id"] for i in res_json["items"]]

    # Matches round title, questions, notes, interviewers, job company/position, research title/org.
    assert search("consistent hashing") == [j1["id"]]
    assert search("WAL replication") == [j1["id"]]
    assert search("Quillstone") == [j1["id"]]
    assert search("Backend Intern") == [j1["id"]]
    assert search("Kalman") == [r1["id"]]
    assert search("Bring slides") == [r1["id"]]
    assert search("Anselm") == [r1["id"]]
    assert search("Robotics PhD") == [r1["id"]]
    assert search("Veldmark") == [r1["id"]]

    # LIKE wildcards `%` and `_` are escaped literally.
    assert search("100%") == [j1["id"]]
    assert search("100%x") == []
    assert search("Jonas_Ekwall") == [j1["id"]]
    assert search("JonasXEkwall") == []

    # Filters: parent_type, interview_type, outcome, min_rating.
    assert [
        i["id"] for i in ana.get(f"{API}/interviews", params={"parent_type": "job"}).json()["items"]
    ] == [j1["id"]]
    assert [
        i["id"]
        for i in ana.get(f"{API}/interviews", params={"parent_type": "research"}).json()["items"]
    ] == [r1["id"]]
    assert [
        i["id"]
        for i in ana.get(f"{API}/interviews", params={"interview_type": "panel"}).json()["items"]
    ] == [r1["id"]]
    assert [
        i["id"] for i in ana.get(f"{API}/interviews", params={"outcome": "passed"}).json()["items"]
    ] == [j1["id"]]
    assert [
        i["id"] for i in ana.get(f"{API}/interviews", params={"min_rating": 4}).json()["items"]
    ] == [j1["id"]]
    assert ana.get(f"{API}/interviews", params={"min_rating": 0}).status_code == 422
    assert ana.get(f"{API}/interviews", params={"min_rating": 6}).status_code == 422

    # Pagination.
    p1 = ana.get(f"{API}/interviews", params={"page": 1, "page_size": 1, "sort": "title"}).json()
    p2 = ana.get(f"{API}/interviews", params={"page": 2, "page_size": 1, "sort": "title"}).json()
    assert p1["total"] == 2 and p1["page"] == 1 and p1["page_size"] == 1
    assert [i["id"] for i in p1["items"]] == [r1["id"]]
    assert [i["id"] for i in p2["items"]] == [j1["id"]]


def test_auth_and_csrf_required_on_interview_routes(client: TestClient, raw_client: TestClient):
    assert client.get(f"{API}/interviews").status_code == 401
    fake_id = "00000000-0000-0000-0000-000000000001"
    assert client.get(research_rounds(fake_id)).status_code == 401
    assert raw_client.post(research_rounds(fake_id), json={"title": "x"}).status_code == 403
    assert raw_client.patch(f"{research_rounds(fake_id)}/{fake_id}", json={}).status_code == 403
    assert raw_client.delete(f"{research_rounds(fake_id)}/{fake_id}").status_code == 403


def test_migration_0011_downgrade_cleans_research_rounds_and_upgrades_back(ana, db: Session):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect, text

    from tests.conftest import engine

    job = make_job(ana)
    res = make_research(ana)
    jr = ana.post(rounds(job["id"]), json={"title": "Keep me"}).json()
    ana.post(research_rounds(res["id"]), json={"title": "Drop on 0010"})
    db.close()

    config = Config("alembic.ini")
    try:
        command.downgrade(config, "0010")
        cols = {c["name"] for c in inspect(engine).get_columns("job_interviews")}
        assert "research_id" not in cols
        with engine.connect() as conn:
            remaining = conn.execute(text("SELECT id FROM job_interviews")).scalars().all()
            assert [str(r) for r in remaining] == [jr["id"]]
    finally:
        command.upgrade(config, "head")
    cols_after = {c["name"] for c in inspect(engine).get_columns("job_interviews")}
    assert "research_id" in cols_after


def test_interview_writes_are_rate_limited_per_user(ana, second_client):
    job = make_job(ana)
    for i in range(60):
        assert ana.post(rounds(job["id"]), json={"title": f"R{i}"}).status_code in (201, 422), i
    limited = ana.post(rounds(job["id"]), json={"title": "one too many"})
    assert limited.status_code == 429
    # Reads still work, and other users are not affected.
    assert ana.get(rounds(job["id"])).status_code == 200
    other = make_job(second_client)
    assert second_client.post(rounds(other["id"]), json={"title": "R"}).status_code == 201
