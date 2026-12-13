# Architecture

CareerLab is a monorepo with three parts: a Next.js frontend, a FastAPI backend and a
PostgreSQL database. `docker-compose.yml` runs all three locally.

```mermaid
flowchart LR
    Browser["Browser"] -->|"pages"| Web["Next.js<br/>frontend/"]
    Browser -->|"/api/v1/* (same origin)"| Web
    Web -->|"rewrite /api/v1/*"| Api["FastAPI<br/>backend/"]
    Api -->|"SQLAlchemy"| Db[("PostgreSQL")]
```

The browser only talks to the frontend's origin. Next.js forwards `/api/v1/*` to the API
(`rewrites` in `frontend/next.config.ts`), so the session cookie is first-party and CORS is not
needed in a deployment that uses this proxy. The rewrite target comes from `API_URL` and is fixed
when the frontend is built. Locally, the API also allows the one origin set in `FRONTEND_ORIGIN`.

`GET /health` and the Swagger docs (`/docs`, `/openapi.json`) are served by the API directly.

## Backend

`backend/app/` is organised as one module per domain, each split into the same layers:

```mermaid
flowchart TB
    Router["router.py<br/>HTTP, auth, CSRF check, response models"] --> Service["service.py<br/>business rules, ownership checks, queries"]
    Service --> Models["models.py<br/>SQLAlchemy tables"]
    Router -.-> Schemas["schemas.py<br/>Pydantic input and output"]
    Service -.-> Schemas
    Models --> Db[("PostgreSQL")]
```

- **Domains:** `auth`, `jobs`, `interviews`, `research`, `projects`, `contacts`, `reminders`,
  `notes`, `nudges`, `calendar`, `digest`, `activity`, `dashboard`, `export`. `interviews` stores
  rounds per job application or research opportunity and powers the cross-application `/interviews`
  hub (upcoming rounds and searchable Question bank); `research` is positions and programs to apply
  to; `projects` is the user's own research, with its submissions and milestones; `nudges` tracks
  quiet applications and contacts with snoozes; `calendar` serves the private iCalendar feed;
  `digest` builds and sends daily summary emails; and `export` generates full JSON workspace
  archives and formula-safe CSV downloads.
- **Routers contain no queries.** They validate input, call one service function and return
  the result.
- **Every service function takes the current user** and filters by `user_id`. A record that is
  missing or belongs to someone else raises `404`, so the API does not reveal that it exists.
- **Shared code** is in `app/core/`: settings, the database engine, the error envelope, list
  pagination and sorting, all-or-nothing bulk helpers, password hashing and tokens, and the
  in-memory rate limiter.
- **Polymorphic links** (notes, reminders, contact links, nudge snoozes and activity rows pointing
  at a job, research opportunity, research project or contact; contact links do not accept
  projects, and nudge snoozes apply to jobs, research and contacts) cannot use foreign keys.
  `app/modules/entities.py` checks that the target belongs to the user before a link is created,
  and removes the dependents (`notes`, `reminders`, `contact_links` and `nudge_snoozes`) when
  the target is deleted.
- **Activity logs** are written by the services in the same transaction as the change they
  describe. The dashboard reads them back. Rows are never updated or deleted by the app.
- **Migrations** are Alembic scripts in `backend/alembic/versions/`. The Docker image runs
  `alembic upgrade head` before it starts Uvicorn.

### A request, step by step

```mermaid
sequenceDiagram
    participant B as Browser
    participant R as Router
    participant D as Dependencies
    participant S as Service
    participant P as PostgreSQL
    B->>R: PATCH /api/v1/jobs/{id} (cookie, X-Requested-With)
    R->>D: require_csrf, current_user
    D->>P: load user from the token
    D-->>R: user
    R->>S: update_job(db, user, id, data)
    S->>P: SELECT ... WHERE id AND user_id
    S->>P: UPDATE job, INSERT activity_logs
    S->>P: COMMIT
    S-->>R: job
    R-->>B: 200 JSON
```

## Authentication

- Passwords are hashed with Argon2.
- Login sets `careerlab_session`, a signed JWT (HS256) in an `HttpOnly`, `SameSite=Lax` cookie
  that expires after 7 days. It is `Secure` when `COOKIE_SECURE=true`.
- When `GOOGLE_CLIENT_ID` is configured, `POST /auth/google` verifies Google ID tokens against
  Google's JWKS and signs in (or creates) the account, setting the same session cookie. The
  account is found by Google's account ID (`users.google_sub`) first, then by verified email.
  Registration does not verify emails, so the first Google sign-in to a password account treats
  Google as the proof of ownership: it links the account, replaces the password with a random one
  and increments `token_version`, so whoever registered the address first loses access.
- The token carries the user's `token_version`. Changing the password increments it, which signs
  out every other device.
- `POST`, `PUT`, `PATCH` and `DELETE` need the header `X-Requested-With: CareerLab`, otherwise
  the API returns `403`.
- Non-session endpoints carry their own credentials: `GET /calendar/{token}.ics` matches the
  SHA-256 hash of the secret URL token against `users.calendar_token_hash`,
  `/notifications/email/unsubscribe` verifies a signed HS256 unsubscribe JWT (`JWT_SECRET`), and
  `POST /internal/digests` requires `Authorization: Bearer <CRON_SECRET>`.
- Account deletion (`POST /auth/delete-account`) requires confirming the account's email address
  and re-authenticating (the password, or a fresh Google sign-in for Google accounts), then removes the `users` row (cascading across all user-owned tables) and clears the session cookie.
- The login, Google sign-in, register, password-change, account deletion, `.ics` feed (including
  per-IP misses), interview round writes and export endpoints (`GET /account/export` and `GET /account/export/{dataset}.csv`) are rate limited in
  memory. See [api.md](api.md).

## Frontend

`frontend/` is a Next.js App Router app.

- `app/(auth)/` holds the login and register pages (including optional Google sign-in when
  `NEXT_PUBLIC_GOOGLE_CLIENT_ID` is set). `app/(app)/` holds everything behind login,
  inside a shared shell with the sidebar, command palette, keyboard shortcuts and header bell.
- `proxy.ts` redirects visitors without a session cookie to `/login`. It only checks that the
  cookie exists. The API is the real authority, and the client sends the user to login when the
  API answers `401`.
- `lib/api.ts` is the single typed API client. It adds the CSRF header to mutations and turns
  every failure into an `ApiError`.
- TanStack Query handles data fetching and caching. Every data view has a loading skeleton, an
  empty state and an error state with a retry button.
- List filters, sort order, page and view (table or Kanban) are kept in the URL.
- Date-only comparisons ("due today") use the browser's local date, sent as `today` on the
  dashboard summary, upcoming deadlines, overdue research, nudges, projects and the contacts
  follow-up filter. The API only knows UTC, so it accepts a date within one day of UTC and falls
  back to the UTC date.
- A `2xx` response that is not JSON (a hosting page for a sleeping server) becomes an
  `ApiError` with status `502`, which gets the same retry as other gateway errors.
- Kanban drag and drop uses dnd-kit. A move updates the card at once and rolls back with an error
  message if the save fails.
- The `/interviews` hub brings together upcoming and past interview rounds across both job
  applications and research opportunities, along with a searchable Question bank across
  applications.
- Keyboard shortcuts (`components/keyboard-shortcuts.tsx`, `?` for help, `g` navigation including
  `g` then `i` for Interviews, `c` create, `f` search, `j`/`k`/`Enter`/`x`/`Esc` row navigation
  and selection), the command palette (`⌘K` / `Ctrl+K` / `/`, `components/command-palette.tsx`)
  and the floating bulk actions bar (`components/bulk-actions.tsx`) work across the signed-in app.
- The security headers `X-Frame-Options`, `X-Content-Type-Options` and `Referrer-Policy` are set
  in `next.config.ts`.

## Docker and CI

- `docker compose up` starts `db` (PostgreSQL 16, also creates the `careerlab_test` database on
  first start), `api` (port 8000) and `web` (port 3000). The database and API ports are published on
  `127.0.0.1` only.
- The API image contains the application, the migrations and `scripts/`, and leaves out tests.
  It runs as a non-root user.
- `.github/workflows/ci.yml` runs backend lint, type checks and tests, the frontend lint,
  type check and build, a gitleaks scan of the full history, and on pull requests the Playwright
  end-to-end suite against the full Compose stack.
- Vercel Cron (`frontend/vercel.json`) calls `GET /api/cron/digest` daily between 07:00 and 08:00
  UTC. That route handler checks `CRON_SECRET` and calls `POST /api/v1/internal/digests`, retrying
  while the API wakes up.
- `.github/workflows/digest.yml` is the backup: later in the day (and via `workflow_dispatch`) it
  calls the same endpoint using the `DIGEST_URL` and `CRON_SECRET` Actions secrets. It does nothing
  for users already handled that day.
