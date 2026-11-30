import enum
import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.modules.contacts.schemas import ContactOut
from app.modules.entity_types import LinkableType
from app.modules.interviews.schemas import InterviewOut
from app.modules.jobs.schemas import JobOut
from app.modules.notes.schemas import NoteOut
from app.modules.projects.models import ProjectStage, ProjectType
from app.modules.projects.schemas import MilestoneOut, SubmissionOut
from app.modules.reminders.schemas import ReminderOut
from app.modules.research.schemas import ResearchOut


class ExportDataset(enum.StrEnum):
    jobs = "jobs"
    research = "research"
    interviews = "interviews"
    projects = "projects"
    contacts = "contacts"


class ExportUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: str
    email_digest: bool
    created_at: datetime


class ExportProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    project_type: ProjectType
    stage: ProjectStage
    topic: str | None
    description: str | None
    institution: str | None
    notes: str | None
    target_date: date | None
    created_at: datetime
    updated_at: datetime


class ExportContactLinkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    contact_id: uuid.UUID
    entity_type: LinkableType
    entity_id: uuid.UUID


class WorkspaceExportOut(BaseModel):
    exported_at: datetime
    user: ExportUserOut
    jobs: list[JobOut]
    research: list[ResearchOut]
    interviews: list[InterviewOut]
    projects: list[ExportProjectOut]
    project_submissions: list[SubmissionOut]
    project_milestones: list[MilestoneOut]
    contacts: list[ContactOut]
    contact_links: list[ExportContactLinkOut]
    notes: list[NoteOut]
    reminders: list[ReminderOut]
