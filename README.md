# CareerLab

CareerLab is a private workspace for tracking job applications, research
opportunities, your own research projects, contacts, deadlines and reminders. It
replaces the spreadsheet, bookmarks and notes a student or early-career professional
would otherwise juggle.

**Live demo:** <https://careerlab-opal.vercel.app>. The API runs on a free tier that
sleeps when idle, so the first load after a pause can take about a minute.

![CareerLab dashboard](docs/screenshots/dashboard.png)

The screenshots in this repo use invented data from the demo seed script.

## Features

- Register, log in (or sign in with Google when configured), log out, edit your profile and change your password.
- Create, view, edit and delete job applications, research opportunities, contacts,
  reminders and notes.
- Move jobs and research opportunities between statuses from a form or by dragging cards
  on a Kanban board. Each card also has a status menu that works from the keyboard.
- Jobs and internships: an All / Jobs / Internships switch, co-ops, apprenticeships, freelance and graduate programs, plus optional source, start and end dates with a duration, pay period, visa sponsorship and academic credit.
- Research detail pages have a required-documents checklist and publication links.
- Research Projects track your own research, such as a paper, thesis or course project, from
  idea to publication: the conferences or journals you plan to submit to (a rejected paper can
  go to another venue), deadlines, a milestone checklist with progress, notes and reminders.
  This is different from Research Opportunities, which tracks positions and programs you apply
  to, such as a research assistant job or a PhD. A project has a stage, which you can change
  from a form or on a Kanban board.
- Reminders have overdue, upcoming and completed views, with search and sorting. The header
  bell shows incomplete reminders that are overdue or due in the next 3 days.
- A dashboard with nine summary cards (including Active research projects), job and
  opportunity pipelines, follow-up nudges, upcoming deadlines (including submission deadlines and
  milestones), a section for overdue reminders and research items (shown only when there are
  some) and recent activity, all computed from the database on each request. "Today" is the
  browser's local date.
- An analytics page with status charts, monthly activity counts, job and research conversion
  funnels, interview performance metrics (pass rate, average rating and rounds by type), and a
  job source breakdown.
- Search, filters, sorting and pagination on every list. Filters live in the URL.
- Edit status, priority, stage and dates right in the jobs, research and projects tables.
- Bulk actions: tick rows in a table to change their status (or priority, or stage) or delete
  them together. Each bulk change is all or nothing.
- A private calendar subscription link (Settings) for Google Calendar, Apple Calendar or
  Outlook, with open deadlines, interviews, follow-ups, submission deadlines, milestones and
  reminders. Only a hash of the link is stored, so it is shown once and can be reset.
- Follow-up nudges on the dashboard: applications waiting 14+ days for a reply, and contacts
  on active work not reached in 60+ days. Snooze one for a week, or mark a contact as
  contacted today.
- An opt-in daily email digest (Settings) of overdue items, the next 7 days and follow-ups,
  with a one-click unsubscribe. See [Email digest setup](#email-digest-setup).
- Data export and account deletion (Settings): download a full workspace JSON archive or
  individual CSVs (`jobs`, `research`, `interviews`, `projects` and `contacts`, with UTF-8 BOM
  and spreadsheet formula-injection protection), or permanently delete your account.
- Interview rounds on both job applications and research opportunities: type, date and length,
  where, interviewers, outcome, a 1 to 5 rating of how it went, the questions asked and whether a
  thank-you note was sent. The next round is marked, scheduled rounds appear in the calendar feed,
  and the `/interviews` hub brings together upcoming rounds and a searchable Question bank across
  applications.
- Keyboard shortcuts and command palette: press `⌘K` (or `Ctrl+K` / `/`) to search jobs,
  research, interview rounds and questions, projects and contacts, jump to pages or create
  records, or `?` for the shortcut list (`g` then a letter goes to a page — including `g` then `i`
  for Interviews — `c` creates, `f` focuses search, and `j`, `k`, `Enter`, `x` and `Esc` move
  through, open, tick and clear table rows).
- An activity timeline on each job, research opportunity, research project and contact.
- Light and dark themes, and layouts for desktop, tablet and phone widths.
- Every record belongs to one user. Another user's record returns `404`.

| Kanban board | Research detail |
|---|---|
| ![Kanban board](docs/screenshots/kanban.png) | ![Research detail page](docs/screenshots/research-detail.png) |

![Research project page with submissions, milestones, notes and activity](docs/screenshots/project-detail.png)

| Phone width (375px) | Dark mode |
|---|---|
| ![Dashboard at phone width](docs/screenshots/dashboard-mobile.png) | ![Dashboard in dark mode](docs/screenshots/dashboard-dark.png) |

## Tech stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, Alembic, Argon2 password hashes,
  signed JWT in an HttpOnly cookie.
- **Database:** PostgreSQL 16.
- **Frontend:** Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui components,
  TanStack Query, React Hook Form, Zod, Recharts, dnd-kit.
- **Tests:** pytest against a real PostgreSQL database, Playwright for end-to-end tests.
- **Tooling:** Docker Compose, GitHub Actions (lint, type checks, tests, build, gitleaks).

See [docs/architecture.md](docs/architecture.md) for how the pieces fit together.

## Quick start with Docker

You need Docker with Compose. Ports 3000, 8000 and 5433 must be free.

```bash
git clone https://github.com/roybipro/careerlab.git
cd careerlab
cp .env.example .env
docker compose up --build
```

Then open:

- the app: <http://localhost:3000>
- the API docs (Swagger): <http://localhost:8000/docs>
- the health check: <http://localhost:8000/health>

The first start builds three images and applies the database migrations, so it takes a few
minutes. `.env.example` leaves `JWT_SECRET` empty. Compose then uses a development-only
secret, so this setup is for local use only: the API refuses that secret (and the other values
published in this repository) when `COOKIE_SECURE=true` or on Render. Compose publishes the
database (5433) and the API (8000) on `127.0.0.1` only, so they are not reachable from other
machines. Register an account on the login page to start.

### Optional: load demo data

The seed script creates one account (`demo@example.com`) with invented companies, people and
dates relative to today. You choose the password, and it is never stored in the repo:

```bash
docker compose exec -e DEMO_PASSWORD='choose-a-password' api python scripts/seed_demo.py
```

The password must be 10 to 128 characters. The script only runs against `localhost` or the
Compose database host, and it stops if the account already exists. Pass `--allow-remote` to
override the host check. [docs/demo-script.md](docs/demo-script.md) shows how to remove the
account and seed again.

To stop the stack, press Ctrl+C or run `docker compose down`. Add `-v` to delete the database
volume as well.

## Local development without Docker for the app

The database still runs in Docker. The backend and frontend run on your machine.

```bash
cp .env.example .env
# Set JWT_SECRET in .env, at least 32 characters. Generate one with:
python3 -c "import secrets; print(secrets.token_urlsafe(48))"

docker compose up -d db

# Backend (Python 3.12), in one terminal
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
# Install the dependencies listed in pyproject.toml (the project is not packaged for pip)
python -c "import tomllib; p = tomllib.load(open('pyproject.toml', 'rb'))['project']; print('\n'.join(p['dependencies'] + p['optional-dependencies']['dev']))" > .venv/requirements.txt
pip install -r .venv/requirements.txt
alembic upgrade head
uvicorn app.main:app --reload

# Frontend (Node 24), in another terminal
cd frontend
npm ci
npm run dev
```

The frontend is at <http://localhost:3000> and proxies `/api/v1/*` to the backend at
`http://localhost:8000`. Set `API_URL` in `.env` to point it somewhere else; it is read at
build time. Every variable is described in [.env.example](.env.example).

## Tests

Backend tests need the database from Compose (`docker compose up -d db`), which also creates
a separate `careerlab_test` database. The tests never touch the `careerlab` database.

```bash
cd backend
source .venv/bin/activate
ruff check .
mypy app
pytest
```

Frontend checks:

```bash
cd frontend
npm run lint
npm run typecheck
npm run build
```

End-to-end tests run against the full stack. Start it first with `docker compose up -d --build`.
The tests register several users from one IP, so start the stack with a higher registration
limit than the default of 5 per minute (and the all-IPs limit of 30, which back-to-back runs would share):

```bash
RATE_LIMIT_REGISTER_PER_MINUTE=1000 RATE_LIMIT_REGISTER_GLOBAL_PER_MINUTE=1000 docker compose up -d --build
cd frontend
npx playwright install chromium
npm run test:e2e
```

## Documentation

- [Architecture](docs/architecture.md)
- [Database and ER diagram](docs/database.md)
- [API reference](docs/api.md)
- [Two-minute demo script](docs/demo-script.md)
- [Deployment guide](docs/deployment.md) (Neon, Render and Vercel)
- [Contributing](CONTRIBUTING.md)

## Email digest setup

The digest is off until email is configured. Without it, Settings says email is not set up.

1. Create a [Resend](https://resend.com) account, verify a sending domain, and create an API key.
2. On the API (Render), set `RESEND_API_KEY` and `EMAIL_FROM`, for example
   `CareerLab <digest@yourdomain.com>`. `render.yaml` also generates a `CRON_SECRET`.
3. On Vercel, add the environment variable `CRON_SECRET` for Production, with the same value as on
   Render, then redeploy. Vercel Cron (`frontend/vercel.json`) then calls `/api/cron/digest` every
   day between 07:00 and 08:00 UTC, which asks the API to send the digests. To check it, open the
   project's **Settings**, **Cron Jobs**, click **Run** and look at the logs.
4. Optional backup, for a day when Vercel Cron fails: in the GitHub repository, add two Actions
   secrets, `DIGEST_URL`, which is the site URL such as `https://careerlab-opal.vercel.app` with no
   trailing slash, and the same `CRON_SECRET`. `.github/workflows/digest.yml` then calls the API
   later in the day. GitHub often starts it hours late, so it is only a backup.

Each user is handled once a day, so the two do not send twice and a retry is safe.

## Known limits

- The API may be hosted on a free tier that sleeps when idle, so the first request after a
  pause can be slow. Loading screens and the login and register buttons say so after about
  10 seconds.
- There is no password reset (it needs email). Someone who forgets their password loses
  access to their data, and the register page says so.
- Rate limit counters are kept in memory. They reset when the API restarts and only work with
  a single API instance.
- A stolen session cookie stays valid until it expires after 7 days or the password changes.
- Registration is open and emails are not verified, so an address is not confirmed as real.
  Signing in with Google proves it: the first Google sign-in to an account with a password
  replaces that password and signs out other sessions, so the account then signs in with Google
  only (there is no way to set a password without the current one).
- Deletes are permanent (including account deletion in Settings). There is no trash or undo.
- The email digest goes out once a day between 07:00 and 08:00 UTC for everyone, because the API has no user
  time zone. Its dates are UTC dates. In-app reminder alerts are still calculated when a page
  asks for them.

## License

[MIT](LICENSE)
