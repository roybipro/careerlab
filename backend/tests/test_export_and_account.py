import csv
import io
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.activity.models import ActivityLog
from app.modules.auth.models import User
from app.modules.contacts.models import Contact, ContactLink
from app.modules.export.service import (
    CONTACTS_CSV_COLUMNS,
    INTERVIEWS_CSV_COLUMNS,
    JOBS_CSV_COLUMNS,
    PROJECTS_CSV_COLUMNS,
    RESEARCH_CSV_COLUMNS,
    UTF8_BOM,
)
from app.modules.interviews.models import JobInterview
from app.modules.jobs.models import JobApplication
from app.modules.notes.models import Note
from app.modules.nudges.models import NudgeSnooze
from app.modules.projects.models import ProjectMilestone, ProjectSubmission, ResearchProject
from app.modules.reminders.models import Reminder
from app.modules.research.models import ResearchOpportunity
from tests.conftest import PASSWORD, register_user

API = "/api/v1"
COOKIE = "careerlab_session"

ALL_USER_MODELS: tuple[type[Any], ...] = (
    JobApplication,
    JobInterview,
    ResearchOpportunity,
    ResearchProject,
    ProjectSubmission,
    ProjectMilestone,
    Contact,
    ContactLink,
    Note,
    Reminder,
    NudgeSnooze,
    ActivityLog,
)


def _populate_full_workspace(client: TestClient, tag: str) -> dict[str, Any]:
    """Create at least one record in all 12 user-owned tables via the public API."""
    now = datetime.now(UTC)
    today = now.date()

    # Enable calendar token so calendar_token_hash is populated on User.
    feed = client.post(f"{API}/calendar/feed")
    assert feed.status_code == 200, feed.text

    job1 = client.post(
        f"{API}/jobs",
        json={
            "company_name": f"Alpha {tag}",
            "position_title": f"Backend Engineer {tag}",
            "status": "interview",
            "priority": "high",
            "job_type": "remote",
            "employment_type": "full_time",
            "location": "Berlin",
            "salary_min": 60000,
            "salary_max": 80000,
            "pay_period": "yearly",
            "source": "referral",
            "application_date": (today - timedelta(days=20)).isoformat(),
            "deadline": (today + timedelta(days=5)).isoformat(),
            "visa_sponsorship": "yes",
            "academic_credit": False,
            "job_url": "https://alpha.example/jobs/1",
            "notes": f"Job notes {tag}",
        },
    ).json()

    job2 = client.post(
        f"{API}/jobs",
        json={
            "company_name": f"Beta {tag}",
            "position_title": f"Platform Intern {tag}",
            "status": "applied",
            "source": "linkedin",
            "academic_credit": True,
        },
    ).json()

    opp = client.post(
        f"{API}/research",
        json={
            "title": f"ML Fellowship {tag}",
            "organization": f"ETH {tag}",
            "status": "interview",
            "opportunity_type": "fellowship",
            "funding_status": "fully_funded",
            "funding_amount": "CHF 2500/mo",
            "country": "Switzerland",
            "department": "CS",
            "laboratory": "Systems Lab",
            "professor_name": f"Prof. {tag}",
            "professor_email": f"prof.{tag}@eth.example",
            "application_date": (today - timedelta(days=10)).isoformat(),
            "deadline": (today + timedelta(days=10)).isoformat(),
            "website": "https://eth.example/lab",
            "notes": f"Research notes {tag}",
        },
    ).json()

    job_iv = client.post(
        f"{API}/jobs/{job1['id']}/interviews",
        json={
            "title": f"System Design {tag}",
            "interview_type": "technical",
            "outcome": "passed",
            "scheduled_at": (now - timedelta(days=2)).isoformat(),
            "duration_minutes": 60,
            "location": "https://meet.example/1",
            "interviewers": "Alice",
            "rating": 5,
            "thank_you_sent": True,
            "questions": f"Explain Raft {tag}",
            "notes": f"Went great {tag}",
        },
    ).json()

    res_iv = client.post(
        f"{API}/research/{opp['id']}/interviews",
        json={
            "title": f"Lab Intro {tag}",
            "interview_type": "video",
            "outcome": "pending",
            "scheduled_at": (now + timedelta(days=3)).isoformat(),
            "thank_you_sent": False,
        },
    ).json()

    project = client.post(
        f"{API}/projects",
        json={
            "title": f"Distributed Consensus {tag}",
            "project_type": "thesis",
            "stage": "writing",
            "institution": f"TU {tag}",
            "topic": "Consensus",
            "description": f"Thesis description {tag}",
            "target_date": (today + timedelta(days=60)).isoformat(),
            "notes": f"Project notes {tag}",
        },
    ).json()

    sub = client.post(
        f"{API}/projects/{project['id']}/submissions",
        json={
            "venue_name": f"OSDI {tag}",
            "venue_type": "conference",
            "status": "planned",
            "paper_deadline": (today + timedelta(days=30)).isoformat(),
        },
    ).json()

    mile = client.post(
        f"{API}/projects/{project['id']}/milestones",
        json={
            "title": f"Draft evaluation {tag}",
            "due_date": (today + timedelta(days=15)).isoformat(),
            "is_done": False,
        },
    ).json()

    contact = client.post(
        f"{API}/contacts",
        json={
            "name": f"Maya {tag}",
            "contact_type": "recruiter",
            "organization": f"Alpha {tag}",
            "position": "Staff Recruiter",
            "email": f"maya.{tag}@alpha.example",
            "linkedin_url": "https://linkedin.example/in/maya",
            "website": "https://maya.example",
            "last_contacted_at": (today - timedelta(days=15)).isoformat(),
            "next_follow_up_at": (today + timedelta(days=2)).isoformat(),
            "notes": f"Contact notes {tag}",
        },
    ).json()

    link = client.post(
        f"{API}/contacts/{contact['id']}/links",
        json={"entity_type": "job", "entity_id": job1["id"]},
    ).json()

    note = client.post(
        f"{API}/notes",
        json={
            "entity_type": "job",
            "entity_id": job1["id"],
            "kind": "interview_feedback",
            "content": f"Feedback {tag}",
        },
    ).json()

    reminder = client.post(
        f"{API}/reminders",
        json={
            "title": f"Send thank-you {tag}",
            "description": f"Reminder desc {tag}",
            "due_at": (now + timedelta(days=1)).isoformat(),
            "related_type": "job",
            "related_id": job1["id"],
        },
    ).json()

    snooze = client.post(
        f"{API}/nudges/snooze",
        json={"entity_type": "job", "entity_id": job1["id"], "days": 7},
    )
    assert snooze.status_code == 204, snooze.text

    return {
        "jobs": [job1, job2],
        "research": [opp],
        "interviews": [job_iv, res_iv],
        "project": project,
        "submission": sub,
        "milestone": mile,
        "contact": contact,
        "link": link,
        "note": note,
        "reminder": reminder,
    }


def _parse_csv(text: str) -> tuple[list[str], list[list[str]]]:
    assert text.startswith(UTF8_BOM)
    reader = csv.reader(io.StringIO(text.removeprefix(UTF8_BOM)))
    rows = list(reader)
    assert len(rows) >= 1
    return rows[0], rows[1:]


# ---- Export authentication & headers --------------------------------------------


def test_exports_require_authentication(client: TestClient) -> None:
    assert client.get(f"{API}/account/export").status_code == 401
    for ds in ("jobs", "research", "interviews", "projects", "contacts"):
        assert client.get(f"{API}/account/export/{ds}.csv").status_code == 401


def test_json_export_empty_account_and_sensitive_fields_excluded(client: TestClient) -> None:
    user = register_user(client, "ana@x.com", "Ana Lima")
    client.post(f"{API}/calendar/feed")  # populate calendar_token_hash

    res = client.get(f"{API}/account/export")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/json")
    today_utc = datetime.now(UTC).strftime("%Y-%m-%d")
    assert (
        res.headers["content-disposition"]
        == f'attachment; filename="careerlab-export-{today_utc}.json"'
    )
    assert res.headers["cache-control"] == "no-store"

    data = res.json()
    assert set(data) == {
        "exported_at",
        "user",
        "jobs",
        "research",
        "interviews",
        "projects",
        "project_submissions",
        "project_milestones",
        "contacts",
        "contact_links",
        "notes",
        "reminders",
    }
    datetime.fromisoformat(data["exported_at"])

    exported_user = data["user"]
    assert set(exported_user) == {"id", "full_name", "email", "email_digest", "created_at"}
    assert exported_user["id"] == user["id"]
    assert exported_user["email"] == "ana@x.com"
    assert exported_user["full_name"] == "Ana Lima"
    assert exported_user["email_digest"] is False
    for forbidden in ("password_hash", "token_version", "calendar_token_hash", "last_digest_on"):
        assert forbidden not in exported_user
        assert forbidden not in res.text

    for collection in (
        "jobs",
        "research",
        "interviews",
        "projects",
        "project_submissions",
        "project_milestones",
        "contacts",
        "contact_links",
        "notes",
        "reminders",
    ):
        assert data[collection] == []


def test_json_export_completeness_ordering_and_user_isolation(
    client: TestClient, second_client: TestClient
) -> None:
    register_user(client, "ana@x.com", "Ana Lima")
    ana_seed = _populate_full_workspace(client, "ana")
    _populate_full_workspace(second_client, "bob")

    res = client.get(f"{API}/account/export")
    assert res.status_code == 200
    data = res.json()

    assert "bob" not in res.text
    assert [j["id"] for j in data["jobs"]] == [j["id"] for j in ana_seed["jobs"]]
    assert [r["id"] for r in data["research"]] == [ana_seed["research"][0]["id"]]
    assert [i["id"] for i in data["interviews"]] == [i["id"] for i in ana_seed["interviews"]]
    assert [p["id"] for p in data["projects"]] == [ana_seed["project"]["id"]]
    assert set(data["projects"][0]) == {
        "id",
        "title",
        "project_type",
        "stage",
        "topic",
        "description",
        "institution",
        "notes",
        "target_date",
        "created_at",
        "updated_at",
    }
    assert [s["id"] for s in data["project_submissions"]] == [ana_seed["submission"]["id"]]
    assert [m["id"] for m in data["project_milestones"]] == [ana_seed["milestone"]["id"]]
    assert [c["id"] for c in data["contacts"]] == [ana_seed["contact"]["id"]]
    assert [lk["id"] for lk in data["contact_links"]] == [ana_seed["link"]["id"]]
    assert set(data["contact_links"][0]) == {
        "id",
        "contact_id",
        "entity_type",
        "entity_id",
    }
    assert [n["id"] for n in data["notes"]] == [ana_seed["note"]["id"]]
    assert [rem["id"] for rem in data["reminders"]] == [ana_seed["reminder"]["id"]]


def test_json_export_rate_limited_10_per_minute_per_user(
    client: TestClient, second_client: TestClient
) -> None:
    register_user(client, "ana@x.com")
    for _ in range(10):
        assert client.get(f"{API}/account/export").status_code == 200
    blocked = client.get(f"{API}/account/export")
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    # Another user has their own bucket.
    assert second_client.get(f"{API}/account/export").status_code == 200


# ---- CSV exports ----------------------------------------------------------------


def test_csv_export_invalid_dataset_returns_422(client: TestClient) -> None:
    register_user(client)
    for bad in ("unknown", "notes", "users", "activity"):
        res = client.get(f"{API}/account/export/{bad}.csv")
        assert res.status_code == 422, bad
        assert res.json()["error"]["code"] == "validation_error"


def test_csv_export_all_five_datasets_headers_ordering_bom_and_isolation(
    client: TestClient, second_client: TestClient
) -> None:
    register_user(client, "ana@x.com")
    ana_seed = _populate_full_workspace(client, "ana")
    _populate_full_workspace(second_client, "bob")
    today_utc = datetime.now(UTC).strftime("%Y-%m-%d")

    expected_columns = {
        "jobs": list(JOBS_CSV_COLUMNS),
        "research": list(RESEARCH_CSV_COLUMNS),
        "interviews": list(INTERVIEWS_CSV_COLUMNS),
        "projects": list(PROJECTS_CSV_COLUMNS),
        "contacts": list(CONTACTS_CSV_COLUMNS),
    }

    for dataset, expected_header in expected_columns.items():
        res = client.get(f"{API}/account/export/{dataset}.csv")
        assert res.status_code == 200, dataset
        assert res.headers["content-type"] == "text/csv; charset=utf-8"
        assert (
            res.headers["content-disposition"]
            == f'attachment; filename="careerlab-{dataset}-{today_utc}.csv"'
        )
        assert res.headers["cache-control"] == "no-store"
        assert "bob" not in res.text
        header, rows = _parse_csv(res.text)
        assert header == expected_header

        if dataset == "jobs":
            # Ordered created_at DESC, id DESC: job2 was created after job1.
            assert [r[0] for r in rows] == ["Beta ana", "Alpha ana"]
            # Check boolean serialization ("true" / "false") and nulls ("").
            academic_idx = header.index("academic_credit")
            salary_idx = header.index("salary_min")
            assert rows[0][academic_idx] == "true"
            assert rows[0][salary_idx] == ""
            assert rows[1][academic_idx] == "false"
            assert rows[1][salary_idx] == "60000"
        elif dataset == "interviews":
            # res_iv was created after job_iv.
            assert len(rows) == 2
            assert rows[0][0] == "research"
            assert rows[0][1] == "ETH ana \u2014 ML Fellowship ana"
            assert rows[1][0] == "job"
            assert rows[1][1] == "Alpha ana \u2014 Backend Engineer ana"
            thank_idx = header.index("thank_you_sent")
            assert rows[0][thank_idx] == "false"
            assert rows[1][thank_idx] == "true"
        elif dataset == "research":
            assert len(rows) == len(ana_seed["research"])
            assert rows[0][0] == "ETH ana"
        elif dataset == "projects":
            assert len(rows) == 1
            assert rows[0][0] == "Distributed Consensus ana"
        elif dataset == "contacts":
            assert len(rows) == 1
            assert rows[0][0] == "Maya ana"
            assert rows[0][header.index("website")] == "https://maya.example"


@pytest.mark.parametrize(
    "payload",
    [
        "=SUM(1,2)",
        "+cmd|' /C calc'!A0",
        "-1+1",
        "@evil",
        "  =1+1",
        "  +cmd",
        "  -2",
        "  @at",
        "\t=1",
        "\rcmd",
        "\ncmd",
    ],
)
def test_csv_export_neutralizes_formula_injection(
    client: TestClient, db: Session, payload: str
) -> None:
    user_info = register_user(client)
    user = db.get(User, uuid.UUID(user_info["id"]))
    assert user is not None
    # Insert directly via ORM so whitespace-preserving payloads (like leading spaces/tabs)
    # are tested verbatim without input-strip validators altering them first.
    job = JobApplication(
        user_id=user.id,
        company_name=payload,
        position_title="Engineer",
        notes=payload,
    )
    db.add(job)
    db.commit()
    db.add(
        JobInterview(
            user_id=user.id,
            job_id=job.id,
            title=payload,
            notes=payload,
        )
    )
    db.commit()

    jobs_res = client.get(f"{API}/account/export/jobs.csv")
    header, rows = _parse_csv(jobs_res.text)
    assert rows[0][header.index("company_name")] == f"'{payload}"
    assert rows[0][header.index("notes")] == f"'{payload}"
    assert rows[0][header.index("position_title")] == "Engineer"

    iv_res = client.get(f"{API}/account/export/interviews.csv")
    iv_header, iv_rows = _parse_csv(iv_res.text)
    assert iv_rows[0][iv_header.index("parent_title")].startswith("'")
    assert iv_rows[0][iv_header.index("title")] == f"'{payload}"
    assert iv_rows[0][iv_header.index("notes")] == f"'{payload}"


def test_csv_export_rate_limited_20_per_minute_per_user(
    client: TestClient, second_client: TestClient
) -> None:
    register_user(client, "ana@x.com")
    for _ in range(20):
        assert client.get(f"{API}/account/export/jobs.csv").status_code == 200
    blocked = client.get(f"{API}/account/export/contacts.csv")
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert second_client.get(f"{API}/account/export/jobs.csv").status_code == 200


# ---- Self-service account deletion ----------------------------------------------


def test_delete_account_requires_csrf_and_authentication(
    client: TestClient, raw_client: TestClient
) -> None:
    assert (
        raw_client.post(
            f"{API}/auth/delete-account", json={"confirm_email": "ana@x.com"}
        ).status_code
        == 403
    )
    assert (
        client.post(f"{API}/auth/delete-account", json={"confirm_email": "ana@x.com"}).status_code
        == 401
    )


def test_delete_account_wrong_email_returns_422_and_preserves_account(
    client: TestClient,
) -> None:
    register_user(client, "ana@x.com")
    res = client.post(f"{API}/auth/delete-account", json={"confirm_email": "wrong@x.com"})
    assert res.status_code == 422
    err = res.json()["error"]
    assert err["code"] == "validation_error"
    assert err["message"] == "Email address does not match your account"
    assert err["details"] == [
        {
            "loc": ["body", "confirm_email"],
            "message": "Email address does not match your account",
            "type": "email_mismatch",
        }
    ]
    # Blank email also fails 422 on confirm_email.
    blank = client.post(f"{API}/auth/delete-account", json={"confirm_email": "   "})
    assert blank.status_code == 422
    assert blank.json()["error"]["details"][0]["loc"] == ["body", "confirm_email"]

    # Session and account remain intact.
    assert client.get(f"{API}/auth/me").status_code == 200


def test_delete_account_rate_limited_5_per_minute_per_user(client: TestClient) -> None:
    register_user(client, "ana@x.com")
    for _ in range(5):
        r = client.post(f"{API}/auth/delete-account", json={"confirm_email": "nope@x.com"})
        assert r.status_code == 422
    blocked = client.post(
        f"{API}/auth/delete-account", json={"confirm_email": "ana@x.com", "password": PASSWORD}
    )
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert client.get(f"{API}/auth/me").status_code == 200


def test_delete_account_cascades_all_12_tables_clears_cookie_and_keeps_other_user(
    client: TestClient, second_client: TestClient, db: Session
) -> None:
    ana = register_user(client, "ana@x.com", "Ana Lima")
    ana_id = uuid.UUID(ana["id"])
    bob_id = uuid.UUID(second_client.get(f"{API}/auth/me").json()["id"])

    _populate_full_workspace(client, "ana")
    _populate_full_workspace(second_client, "bob")

    def table_counts_for(uid: uuid.UUID) -> dict[str, int]:
        return {
            m.__tablename__: (
                db.scalar(select(func.count()).select_from(m).where(m.user_id == uid)) or 0
            )
            for m in ALL_USER_MODELS
        }

    ana_before = table_counts_for(ana_id)
    bob_before = table_counts_for(bob_id)
    assert all(c > 0 for c in ana_before.values()), ana_before
    assert all(c > 0 for c in bob_before.values()), bob_before

    # Case-insensitive & whitespace-trimmed email confirmation succeeds with 204.
    res = client.post(
        f"{API}/auth/delete-account",
        json={"confirm_email": "  ANA@X.COM  ", "password": PASSWORD},
    )
    assert res.status_code == 204
    set_cookie = res.headers["set-cookie"].lower()
    assert f"{COOKIE}=" in set_cookie
    assert "max-age=0" in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie

    # Deleted user is gone from users and all 12 dependent tables.
    db.expire_all()
    assert db.get(User, ana_id) is None
    ana_after = table_counts_for(ana_id)
    assert all(c == 0 for c in ana_after.values()), ana_after

    # Subsequent session check and password login fail cleanly.
    assert client.get(f"{API}/auth/me").status_code == 401
    assert (
        client.post(
            f"{API}/auth/login", json={"email": "ana@x.com", "password": PASSWORD}
        ).status_code
        == 401
    )

    # Bob and every single one of Bob's rows across all 12 tables remain 100% intact.
    assert db.get(User, bob_id) is not None
    assert table_counts_for(bob_id) == bob_before
    assert second_client.get(f"{API}/auth/me").status_code == 200


def test_delete_account_requires_correct_password(client: TestClient) -> None:
    register_user(client, "ana@x.com")
    url = f"{API}/auth/delete-account"

    missing = client.post(url, json={"confirm_email": "ana@x.com"})
    assert missing.status_code == 422
    assert missing.json()["error"]["details"] == [
        {
            "loc": ["body", "password"],
            "message": "Enter your password to confirm",
            "type": "password_required",
        }
    ]

    wrong = client.post(url, json={"confirm_email": "ana@x.com", "password": "not-it-at-all"})
    assert wrong.status_code == 422
    assert wrong.json()["error"]["details"][0]["loc"] == ["body", "password"]
    assert wrong.json()["error"]["details"][0]["type"] == "incorrect_password"

    # A Google token cannot stand in when Google sign-in is off.
    google = client.post(url, json={"confirm_email": "ana@x.com", "google_credential": "x"})
    assert google.status_code == 422
    assert google.json()["error"]["details"][0]["loc"] == ["body", "google_credential"]

    assert client.get(f"{API}/auth/me").status_code == 200


def _google_user(client: TestClient, email: str = "oauth@x.com") -> None:
    claims = {"email": email, "email_verified": True, "name": "OAuth User", "sub": "sub-oauth"}
    with patch("app.modules.auth.service.verify_google_credential", return_value=claims):
        assert client.post(f"{API}/auth/google", json={"credential": "t"}).status_code == 200


def test_delete_account_google_user_reconfirms_with_google(client: TestClient) -> None:
    _google_user(client)
    url = f"{API}/auth/delete-account"

    # The random password a Google account was created with is unknown, so the email
    # alone or a guessed password is not enough.
    assert client.post(url, json={"confirm_email": "oauth@x.com"}).status_code == 422

    # A valid Google token for a different account is refused.
    other = {"email": "someone@else.com", "email_verified": True, "sub": "sub-other"}
    with patch("app.modules.auth.service.verify_google_credential", return_value=other):
        res = client.post(url, json={"confirm_email": "oauth@x.com", "google_credential": "t"})
    assert res.status_code == 422
    assert res.json()["error"]["details"][0]["type"] == "google_mismatch"
    assert client.get(f"{API}/auth/me").status_code == 200

    # Right email, but a different Google account than the one linked here.
    same_email = {"email": "oauth@x.com", "email_verified": True, "sub": "sub-other"}
    with patch("app.modules.auth.service.verify_google_credential", return_value=same_email):
        res = client.post(url, json={"confirm_email": "oauth@x.com", "google_credential": "t"})
    assert res.json()["error"]["details"][0]["type"] == "google_mismatch"

    mine = {"email": "OAuth@X.com", "email_verified": True, "sub": "sub-oauth"}
    with patch("app.modules.auth.service.verify_google_credential", return_value=mine):
        res = client.post(url, json={"confirm_email": "oauth@x.com", "google_credential": "t"})
    assert res.status_code == 204
    assert client.get(f"{API}/auth/me").status_code == 401


def test_delete_account_google_user_after_email_change(client: TestClient) -> None:
    _google_user(client)
    res = client.patch(f"{API}/auth/me", json={"email": "new-email@x.com"})
    assert res.status_code == 200

    url = f"{API}/auth/delete-account"
    # A different Google account claiming the new email is still refused.
    impostor = {"email": "new-email@x.com", "email_verified": True, "sub": "sub-other"}
    with patch("app.modules.auth.service.verify_google_credential", return_value=impostor):
        res = client.post(url, json={"confirm_email": "new-email@x.com", "google_credential": "t"})
    assert res.status_code == 422
    assert res.json()["error"]["details"][0]["type"] == "google_mismatch"

    # The linked Google account (matching sub, even with old Google email) succeeds.
    mine = {"email": "oauth@x.com", "email_verified": True, "sub": "sub-oauth"}
    with patch("app.modules.auth.service.verify_google_credential", return_value=mine):
        res = client.post(url, json={"confirm_email": "new-email@x.com", "google_credential": "t"})
    assert res.status_code == 204
    assert client.get(f"{API}/auth/me").status_code == 401
