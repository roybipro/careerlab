# Database

PostgreSQL 16, managed with Alembic migrations in `backend/alembic/versions/`. Models are in
`backend/app/modules/*/models.py`.

## Conventions

- Every table uses a UUID primary key.
- Every user-owned table has `user_id`, a foreign key to `users` with `ON DELETE CASCADE`.
- Main tables have `created_at` and `updated_at` (timestamps with time zone, stored in UTC).
- Enums are stored as plain text, with `CHECK` constraints added in the migrations.
- `date` fields (deadlines, application dates) are stored as dates with no time zone conversion.
- Deletes are permanent. Deleting a job, research opportunity or contact removes its notes,
  reminders, contact links and nudge snoozes in the same transaction (and deleting a job or
  research opportunity also removes its interview rounds via `ON DELETE CASCADE`). Deleting a
  research project removes its submissions and milestones (foreign keys) and its notes and
  reminders. Activity logs are kept when individual records are deleted.
- Deleting a `users` row (`POST /auth/delete-account`) cascades across all 12 user-owned tables
  (`job_applications`, `job_interviews`, `research_opportunities`, `research_projects`,
  `project_submissions`, `project_milestones`, `contacts`, `contact_links`, `notes`, `reminders`,
  `nudge_snoozes` and `activity_logs`) via `ON DELETE CASCADE`.

## ER diagram

Solid lines are real foreign keys. Dotted lines are polymorphic links: the row stores a type and
an id, and there is **no foreign key** because the target can be in one of several tables. The
service layer checks that the target exists and belongs to the user, and returns `404` if not.

```mermaid
erDiagram
    users ||--o{ job_applications : owns
    users ||--o{ job_interviews : owns
    users ||--o{ research_opportunities : owns
    users ||--o{ research_projects : owns
    users ||--o{ project_submissions : owns
    users ||--o{ project_milestones : owns
    users ||--o{ contacts : owns
    job_applications ||--o{ job_interviews : "job_id (FK)"
    research_opportunities ||--o{ job_interviews : "research_id (FK)"
    research_projects ||--o{ project_submissions : "project_id (FK)"
    research_projects ||--o{ project_milestones : "project_id (FK)"
    users ||--o{ contact_links : owns
    users ||--o{ reminders : owns
    users ||--o{ notes : owns
    users ||--o{ nudge_snoozes : owns
    users ||--o{ activity_logs : owns
    contacts ||--o{ contact_links : "contact_id (FK)"

    contact_links }o..o| job_applications : "entity_id, entity_type=job (no FK)"
    contact_links }o..o| research_opportunities : "entity_id, entity_type=research (no FK)"
    notes }o..o| job_applications : "entity_id, entity_type=job (no FK)"
    notes }o..o| research_opportunities : "entity_id, entity_type=research (no FK)"
    notes }o..o| contacts : "entity_id, entity_type=contact (no FK)"
    nudge_snoozes }o..o| job_applications : "entity_id, entity_type=job (no FK)"
    nudge_snoozes }o..o| research_opportunities : "entity_id, entity_type=research (no FK)"
    nudge_snoozes }o..o| contacts : "entity_id, entity_type=contact (no FK)"
    reminders }o..o| job_applications : "related_id, related_type=job (no FK)"
    reminders }o..o| research_opportunities : "related_id, related_type=research (no FK)"
    notes }o..o| research_projects : "entity_id, entity_type=project (no FK)"
    reminders }o..o| research_projects : "related_id, related_type=project (no FK)"
    activity_logs }o..o| research_projects : "entity_id (no FK, kept after delete)"
    reminders }o..o| contacts : "related_id, related_type=contact (no FK)"
    activity_logs }o..o| job_applications : "entity_id (no FK, kept after delete)"
    activity_logs }o..o| research_opportunities : "entity_id (no FK, kept after delete)"
    activity_logs }o..o| contacts : "entity_id (no FK, kept after delete)"

    users {
        uuid id PK
        string full_name
        string email UK
        string password_hash
        int token_version
        string calendar_token_hash UK
        string google_sub UK
        boolean email_digest
        date last_digest_on
        timestamptz created_at
        timestamptz updated_at
    }
    job_applications {
        uuid id PK
        uuid user_id FK
        string company_name
        string position_title
        string company_website
        string company_logo_url
        string job_url
        text job_description
        string location
        text notes
        string job_type
        string employment_type
        int salary_min
        int salary_max
        string salary_currency
        string pay_period
        string source
        date start_date
        date end_date
        string visa_sponsorship
        boolean academic_credit
        string status
        string priority
        string resume_version
        text cover_letter_ref
        date application_date
        date deadline
        date follow_up_date
        timestamptz interview_at
        timestamptz created_at
        timestamptz updated_at
    }
    job_interviews {
        uuid id PK
        uuid user_id FK
        uuid job_id FK
        uuid research_id FK
        string title
        string interview_type
        timestamptz scheduled_at
        int duration_minutes
        string location
        string interviewers
        string outcome
        int rating
        text questions
        text notes
        boolean thank_you_sent
        timestamptz created_at
        timestamptz updated_at
    }
    research_opportunities {
        uuid id PK
        uuid user_id FK
        string title
        string organization
        string opportunity_type
        string country
        string department
        string laboratory
        string research_area
        string professor_name
        string professor_email
        string professor_website
        text description
        text eligibility
        text language_test_requirements
        text notes
        string website
        string application_url
        string funding_status
        string funding_amount
        jsonb research_interests
        jsonb publication_links
        jsonb required_documents
        string status
        date application_date
        date deadline
        timestamptz created_at
        timestamptz updated_at
    }
    research_projects {
        uuid id PK
        uuid user_id FK
        string title
        string project_type
        string stage
        string topic
        text description
        string institution
        text notes
        date target_date
        timestamptz created_at
        timestamptz updated_at
    }
    project_submissions {
        uuid id PK
        uuid user_id FK
        uuid project_id FK
        string venue_name
        string venue_type
        string venue_url
        date abstract_deadline
        date paper_deadline
        date abstract_submitted_on
        date notification_date
        date submitted_on
        string status
        text feedback
        timestamptz created_at
        timestamptz updated_at
    }
    project_milestones {
        uuid id PK
        uuid user_id FK
        uuid project_id FK
        string title
        date due_date
        boolean is_done
        timestamptz completed_at
        timestamptz created_at
        timestamptz updated_at
    }
    contacts {
        uuid id PK
        uuid user_id FK
        string name
        string email
        string organization
        string position
        string contact_type
        string linkedin_url
        string website
        date last_contacted_at
        date next_follow_up_at
        text notes
        timestamptz created_at
        timestamptz updated_at
    }
    contact_links {
        uuid id PK
        uuid user_id FK
        uuid contact_id FK
        string entity_type
        uuid entity_id
    }
    reminders {
        uuid id PK
        uuid user_id FK
        string title
        text description
        timestamptz due_at
        string related_type
        uuid related_id
        bool is_completed
        timestamptz completed_at
        timestamptz created_at
        timestamptz updated_at
    }
    notes {
        uuid id PK
        uuid user_id FK
        string entity_type
        uuid entity_id
        string kind
        text content
        timestamptz created_at
        timestamptz updated_at
    }
    nudge_snoozes {
        uuid id PK
        uuid user_id FK
        string entity_type
        uuid entity_id
        date until
        timestamptz created_at
        timestamptz updated_at
    }
    activity_logs {
        uuid id PK
        uuid user_id FK
        string entity_type
        uuid entity_id
        string action
        jsonb metadata
        timestamptz created_at
    }
```

## Tables

### users

Name, unique lowercase email, Argon2 hash and `token_version`. Changing the password increments
`token_version`, which invalidates existing session tokens.

- `calendar_token_hash`: SHA-256 hex digest of the private calendar feed token (`UNIQUE`, null
  while the feed is disabled; added in migration `0008`).
- `email_digest`: boolean opt-in for the daily email digest (default `false`; added in migration
  `0009`).
- `last_digest_on`: UTC date the user was last handled by a digest run (sent, or nothing to send),
  so a repeated run does not send twice (added in migration `0009`).
- `google_sub`: Google's stable account ID, set on the first Google sign-in (`UNIQUE`, null for
  accounts that never used Google; added in migration `0012`). Google sign-in looks it up before
  the email.

### job_applications

- `status`: `wishlist` (default), `preparing`, `applied`, `assessment`, `interview`, `offer`,
  `rejected`, `withdrawn`.
- `priority`: `low`, `medium` (default), `high`.
- `job_type` is the work arrangement (`on_site`, `remote`, `hybrid`). `employment_type` is the
  contract (`full_time`, `part_time`, `internship`, `contract`, `temporary`, `co_op`,
  `apprenticeship`, `freelance`, `graduate_program`).
- Optional job options, all null on older rows: `pay_period` (`hourly`, `monthly`, `yearly`,
  `stipend`, `unpaid`), `source` (`linkedin`, `company_website`, `referral`, `job_board`,
  `university_career_center`, `recruiter`, `other`), `start_date`, `end_date`,
  `visa_sponsorship` (`yes`, `no`, `unknown`) and `academic_credit` (boolean).
- A `CHECK` constraint requires `salary_min <= salary_max` when both are set, and another
  requires `start_date <= end_date` when both are set. Each enum column has its own `CHECK`.
- Migration `0005` adds these. Its downgrade sets `employment_type` to NULL for rows using
  `co_op`, `apprenticeship`, `freelance` or `graduate_program` before restoring the old `CHECK`,
  and drops the new columns with their data.

### job_interviews

One interview round of a job application or research opportunity (added for jobs in migration
`0010`, extended to research opportunities in migration `0011`). Deleted with its user, job or
research opportunity (`ON DELETE CASCADE` on `user_id`, `job_id` and `research_id`).

- `job_id`: nullable `uuid`, FK to `job_applications.id` (`ON DELETE CASCADE`).
- `research_id`: nullable `uuid`, FK to `research_opportunities.id` (`ON DELETE CASCADE`).
- `ck_job_interviews_parent`: `(job_id IS NOT NULL) <> (research_id IS NOT NULL)` — each round
  belongs to either a job application or a research opportunity, never both or neither.
- `interview_type`: `phone_screen`, `video`, `onsite`, `technical`, `behavioral`, `case_study`,
  `take_home`, `panel`, `other` (default).
- `outcome`: `pending` (default), `passed`, `not_passed`, `cancelled`.
- `rating`: optional `1` to `5` (`rating IS NULL OR rating BETWEEN 1 AND 5`).
- `duration_minutes`: optional `5` to `1440` (`duration_minutes IS NULL OR duration_minutes BETWEEN 5 AND 1440`).
- Each enum and range column has a `CHECK` constraint.

### research_opportunities

- `status`: `discovered` (default), `interested`, `contacted_professor`, `preparing_documents`,
  `applied`, `interview`, `accepted`, `rejected`, `archived`.
- `funding_status`: `fully_funded`, `partially_funded`, `self_funded`, `unknown` (default).
- `opportunity_type`: `research_assistant`, `research_internship`, `graduate_research_program`,
  `fully_funded_phd`, `masters_scholarship`, `fellowship`, `research_collaboration`,
  `visiting_researcher`.
- `research_interests` is a list of strings, `publication_links` a list of `{title, url}` and
  `required_documents` a checklist of `{name, done}`, all stored as JSONB.

### research_projects, project_submissions and project_milestones

A research project is the user's own work (a paper, thesis or study), separate from
`research_opportunities`, which are positions and programs the user applies to. Added in migration
`0006`, which only adds tables and indexes and widens the `notes` and `reminders` type checks.

- `project_type`: `personal` (default), `university_course`, `thesis`, `research_group`, `other`.
- `stage`: `idea` (default), `literature_review`, `experiments`, `writing`, `submitting`,
  `published`, `paused`. A project is *active* unless it is `published` or `paused`.
- `project_submissions.venue_type`: `conference` (default), `journal`, `workshop`, `other`.
  `status`: `planned` (default), `submitted`, `under_review`, `revisions_requested`, `accepted`,
  `rejected`, `withdrawn`. One project can hold several submissions, so a rejected paper can go to
  another venue. `abstract_deadline` must not be after `paper_deadline` (a `CHECK`, and the API).
  `abstract_submitted_on` (nullable date, added in migration `0007`, which only adds the column) is
  when the abstract went in. Once set, the abstract deadline is no longer an open item.
- `project_milestones.completed_at` is set when `is_done` becomes true and cleared when reopened.
  They are listed by `due_date` with undated ones last.
- Submissions and milestones are deleted with their project (`ON DELETE CASCADE`).
- Dashboard rule: a deadline counts only for a `planned` submission or an undone milestone with a
  date, and only while the project is active. An abstract deadline stops counting once
  `abstract_submitted_on` is set; the paper deadline keeps counting while the status is `planned`.
- Writing a submission or milestone also sets the parent project's `updated_at`, in the same
  transaction.

### contacts and contact_links

A contact can be linked to any number of jobs and research opportunities. A contact survives when
a linked job or opportunity is deleted, and only the link row is removed. `contact_links` is unique
on `(contact_id, entity_type, entity_id)`. `entity_type` is `job` or `research`.

### reminders

`due_at` is required and must include a UTC offset. `related_type` and `related_id` are either both
set or both null (a `CHECK` constraint). A reminder due right now counts as upcoming, not overdue.

### notes

`entity_type` is `job`, `research`, `project` or `contact`. `kind` is `note` (default), `interview_feedback`
or `communication`. A note stays on the record it was written on.

### nudge_snoozes

Hides one record's follow-up nudge until `until` (a date; added in migration `0009`).

- `entity_type` (`CHECK` in `job`, `research`, `contact`) and `entity_id` form a polymorphic link
  with no foreign key.
- Unique constraint `uq_nudge_snoozes_entity` on `(user_id, entity_type, entity_id)` so snoozing
  again moves `until`.
- Cleaned up in the same transaction when the parent job, research opportunity or contact is
  deleted (`app/modules/entities.py`).

### activity_logs

Append-only history written by the services in the same transaction as the change. `action` is one
of `created`, `status_changed`, `deadline_updated`, `interview_scheduled`, `contact_added`,
`archived`, `deleted`, or for projects `stage_changed`, `submission_added`,
`submission_status_changed` and `milestone_completed`. `metadata` stores the item's label, and old and new values for status and
deadline changes, so history stays readable after the item is deleted. Timestamps use
`clock_timestamp()` so events written in one transaction keep their order.

## Indexes

| Table | Index |
|---|---|
| `job_applications`, `research_opportunities` | `(user_id, status)`, `(user_id, deadline)`, `(user_id, created_at)` |
| `job_interviews` | `ix_job_interviews_job_user (job_id, user_id)`, `ix_job_interviews_research_user (research_id, user_id)`, `ix_job_interviews_user_scheduled (user_id, scheduled_at)` |
| `research_projects` | `(user_id, stage)`, `(user_id, created_at)`, `(user_id, target_date)` |
| `project_submissions` | `(user_id, project_id)`, `(user_id, status, paper_deadline)`, `(user_id, status, abstract_deadline)` |
| `project_milestones` | `(user_id, project_id)`, `(user_id, is_done, due_date)` |
| `reminders` | `(user_id, due_at, is_completed)` |
| `notes`, `activity_logs`, `contact_links` | `(user_id, entity_type, entity_id)` |
| `activity_logs` | `(user_id, created_at)` |
| `contacts` | `(user_id, next_follow_up_at)` |

## Migrations

```bash
cd backend
alembic upgrade head       # apply every migration
alembic current            # show the applied revision
```

The Docker image runs `alembic upgrade head` on every start.
