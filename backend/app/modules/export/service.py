import csv
import enum
import io
from collections.abc import Iterable, Sequence
from datetime import UTC, date, datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.contacts.models import Contact, ContactLink
from app.modules.contacts.schemas import ContactOut
from app.modules.export.schemas import (
    ExportContactLinkOut,
    ExportDataset,
    ExportProjectOut,
    ExportUserOut,
    WorkspaceExportOut,
)
from app.modules.interviews.models import JobInterview
from app.modules.interviews.schemas import InterviewOut
from app.modules.jobs.models import JobApplication
from app.modules.jobs.schemas import JobOut
from app.modules.notes.models import Note
from app.modules.notes.schemas import NoteOut
from app.modules.projects.models import ProjectMilestone, ProjectSubmission, ResearchProject
from app.modules.projects.schemas import MilestoneOut, SubmissionOut
from app.modules.reminders.models import Reminder
from app.modules.reminders.schemas import ReminderOut
from app.modules.research.models import ResearchOpportunity
from app.modules.research.schemas import ResearchOut

UTF8_BOM = "\ufeff"
_DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")
_DANGEROUS_STRIPPED = ("=", "+", "-", "@")

JOBS_CSV_COLUMNS = (
    "company_name",
    "position_title",
    "status",
    "priority",
    "job_type",
    "employment_type",
    "location",
    "salary_min",
    "salary_max",
    "pay_period",
    "source",
    "application_date",
    "deadline",
    "start_date",
    "end_date",
    "visa_sponsorship",
    "academic_credit",
    "job_url",
    "notes",
    "created_at",
)

RESEARCH_CSV_COLUMNS = (
    "organization",
    "title",
    "status",
    "opportunity_type",
    "funding_status",
    "funding_amount",
    "country",
    "department",
    "laboratory",
    "professor_name",
    "professor_email",
    "application_date",
    "deadline",
    "website",
    "notes",
    "created_at",
)

INTERVIEWS_CSV_COLUMNS = (
    "parent_type",
    "parent_title",
    "title",
    "interview_type",
    "outcome",
    "scheduled_at",
    "duration_minutes",
    "location",
    "interviewers",
    "rating",
    "thank_you_sent",
    "questions",
    "notes",
    "created_at",
)

PROJECTS_CSV_COLUMNS = (
    "title",
    "project_type",
    "stage",
    "institution",
    "topic",
    "target_date",
    "notes",
    "created_at",
)

CONTACTS_CSV_COLUMNS = (
    "name",
    "contact_type",
    "organization",
    "position",
    "email",
    "website",
    "linkedin_url",
    "last_contacted_at",
    "next_follow_up_at",
    "notes",
    "created_at",
)


def neutralize_formula(value: str) -> str:
    """Neutralize spreadsheet formula injection on string cells."""
    if value.startswith(_DANGEROUS_PREFIXES) or value.lstrip().startswith(_DANGEROUS_STRIPPED):
        return f"'{value}"
    return value


def _format_cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, enum.Enum):
        return neutralize_formula(str(value.value))
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, str):
        return neutralize_formula(value)
    return str(value)


def _render_csv(columns: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    buf = io.StringIO()
    buf.write(UTF8_BOM)
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([_format_cell(cell) for cell in row])
    return buf.getvalue()


def export_workspace(db: Session, user: User, *, now: datetime | None = None) -> WorkspaceExportOut:
    exported_at = datetime.now(UTC) if now is None else now.astimezone(UTC)

    jobs = db.scalars(
        select(JobApplication)
        .where(JobApplication.user_id == user.id)
        .order_by(JobApplication.created_at.asc(), JobApplication.id.asc())
    ).all()
    research = db.scalars(
        select(ResearchOpportunity)
        .where(ResearchOpportunity.user_id == user.id)
        .order_by(ResearchOpportunity.created_at.asc(), ResearchOpportunity.id.asc())
    ).all()
    interviews = db.scalars(
        select(JobInterview)
        .where(JobInterview.user_id == user.id)
        .order_by(JobInterview.created_at.asc(), JobInterview.id.asc())
    ).all()
    projects = db.scalars(
        select(ResearchProject)
        .where(ResearchProject.user_id == user.id)
        .order_by(ResearchProject.created_at.asc(), ResearchProject.id.asc())
    ).all()
    submissions = db.scalars(
        select(ProjectSubmission)
        .where(ProjectSubmission.user_id == user.id)
        .order_by(ProjectSubmission.created_at.asc(), ProjectSubmission.id.asc())
    ).all()
    milestones = db.scalars(
        select(ProjectMilestone)
        .where(ProjectMilestone.user_id == user.id)
        .order_by(ProjectMilestone.created_at.asc(), ProjectMilestone.id.asc())
    ).all()
    contacts = db.scalars(
        select(Contact)
        .where(Contact.user_id == user.id)
        .order_by(Contact.created_at.asc(), Contact.id.asc())
    ).all()
    contact_links = db.scalars(
        select(ContactLink).where(ContactLink.user_id == user.id).order_by(ContactLink.id.asc())
    ).all()
    notes = db.scalars(
        select(Note).where(Note.user_id == user.id).order_by(Note.created_at.asc(), Note.id.asc())
    ).all()
    reminders = db.scalars(
        select(Reminder)
        .where(Reminder.user_id == user.id)
        .order_by(Reminder.created_at.asc(), Reminder.id.asc())
    ).all()

    return WorkspaceExportOut(
        exported_at=exported_at,
        user=ExportUserOut.model_validate(user),
        jobs=[JobOut.model_validate(r) for r in jobs],
        research=[ResearchOut.model_validate(r) for r in research],
        interviews=[InterviewOut.model_validate(r) for r in interviews],
        projects=[ExportProjectOut.model_validate(r) for r in projects],
        project_submissions=[SubmissionOut.model_validate(r) for r in submissions],
        project_milestones=[MilestoneOut.model_validate(r) for r in milestones],
        contacts=[ContactOut.model_validate(r) for r in contacts],
        contact_links=[ExportContactLinkOut.model_validate(r) for r in contact_links],
        notes=[NoteOut.model_validate(r) for r in notes],
        reminders=[ReminderOut.model_validate(r) for r in reminders],
    )


def export_csv(db: Session, user: User, dataset: ExportDataset) -> str:
    match dataset:
        case ExportDataset.jobs:
            jobs = db.scalars(
                select(JobApplication)
                .where(JobApplication.user_id == user.id)
                .order_by(JobApplication.created_at.desc(), JobApplication.id.desc())
            ).all()
            return _render_csv(
                JOBS_CSV_COLUMNS,
                ([getattr(row, col) for col in JOBS_CSV_COLUMNS] for row in jobs),
            )
        case ExportDataset.research:
            research = db.scalars(
                select(ResearchOpportunity)
                .where(ResearchOpportunity.user_id == user.id)
                .order_by(ResearchOpportunity.created_at.desc(), ResearchOpportunity.id.desc())
            ).all()
            return _render_csv(
                RESEARCH_CSV_COLUMNS,
                ([getattr(row, col) for col in RESEARCH_CSV_COLUMNS] for row in research),
            )
        case ExportDataset.interviews:
            interview_rows = db.execute(
                select(JobInterview, JobApplication, ResearchOpportunity)
                .outerjoin(
                    JobApplication,
                    and_(
                        JobApplication.id == JobInterview.job_id,
                        JobApplication.user_id == user.id,
                    ),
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
                .order_by(JobInterview.created_at.desc(), JobInterview.id.desc())
            ).all()
            formatted: list[Sequence[object]] = []
            for interview, job, opp in interview_rows:
                if job is not None:
                    parent_type = "job"
                    parent_title = f"{job.company_name} \u2014 {job.position_title}"
                else:
                    assert opp is not None
                    parent_type = "research"
                    parent_title = f"{opp.organization} \u2014 {opp.title}"
                formatted.append(
                    [
                        parent_type,
                        parent_title,
                        interview.title,
                        interview.interview_type,
                        interview.outcome,
                        interview.scheduled_at,
                        interview.duration_minutes,
                        interview.location,
                        interview.interviewers,
                        interview.rating,
                        interview.thank_you_sent,
                        interview.questions,
                        interview.notes,
                        interview.created_at,
                    ]
                )
            return _render_csv(INTERVIEWS_CSV_COLUMNS, formatted)
        case ExportDataset.projects:
            projects = db.scalars(
                select(ResearchProject)
                .where(ResearchProject.user_id == user.id)
                .order_by(ResearchProject.created_at.desc(), ResearchProject.id.desc())
            ).all()
            return _render_csv(
                PROJECTS_CSV_COLUMNS,
                ([getattr(row, col) for col in PROJECTS_CSV_COLUMNS] for row in projects),
            )
        case ExportDataset.contacts:
            contacts = db.scalars(
                select(Contact)
                .where(Contact.user_id == user.id)
                .order_by(Contact.created_at.desc(), Contact.id.desc())
            ).all()
            return _render_csv(
                CONTACTS_CSV_COLUMNS,
                ([getattr(row, col) for col in CONTACTS_CSV_COLUMNS] for row in contacts),
            )
