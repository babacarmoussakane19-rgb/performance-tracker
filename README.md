# Personal Performance Tracker

*Application de tracking d'habitudes.*

Track habits as measurable data, not just ticks in a box. Log what you did, partial progress
included, and get streaks, consistency scores, trends and weekly and monthly reports computed
from your own entries.

![Dashboard](docs/screenshots/dashboard.png)

| Analytics | Tracking on a phone (dark theme) |
|---|---|
| ![Analytics](docs/screenshots/analytics.png) | <img src="docs/screenshots/tracking-mobile.png" alt="Tracking on a phone" width="280"> |

*Screenshots use generated sample data. The application itself ships without any.*

## Features

- **Habits** of five types (yes/no, amount, duration, count, rating) with four schedules: every
  day, chosen weekdays, several times a week, or a total per week. Archive, restore, categories,
  colours, icons.
- **Daily tracking** with partial completion (45 of 60 minutes is 75%), notes, and navigation to
  any past day. One entry per habit and day, enforced by the database.
- **Streaks** recomputed from history. Days off never break them, and neither does today until it
  is over. "Several times a week" habits have streaks in weeks.
- **Dashboard** with a 26-week heatmap, today's open habits, weekly productivity and insights.
- **Analytics** for the week, the month, 7, 30 or 90 days or any range up to a year, overall and
  per habit. Every chart can be switched to a table.
- **Reports** for each finished week and month, with PDF export.
- **Goals** (totals, streaks, recurring targets) with milestones and a projected date.
- **Insights** from fixed rules, for example a falling completion rate or a target set too high.
  Links between two habits are worded as associations, never as causes.
- **Accounts** with Argon2id password hashing, httpOnly session cookies and strict data isolation.
- Light and dark themes, on desktop, tablet and phone.

Comparisons are only shown when there is enough history on both sides. Otherwise the app says why.

### Known limits

- Reminders only appear while the app is open in a browser tab. There is no push or email.
- There is no "forgot password" flow, because the app does not send email.
- Failed sign-ins are throttled in the memory of each API process
  (see [Deployment](docs/DEPLOYMENT.md)).

## Technology

| Layer | Choice |
|---|---|
| API | Python 3.10+, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic |
| Database | PostgreSQL 14+ |
| Web | React 19, TypeScript (strict), Vite, Tailwind CSS 4, shadcn/ui, Recharts, TanStack Query, React Hook Form, Zod |
| Delivery | Docker Compose, nginx, GitHub Actions |

How the pieces fit, the scoring rules and the database design are explained in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Run it locally

You need Python 3.10+, Node.js 22.12+ and PostgreSQL 14+. Commands are for PowerShell, from the
root of the repository.

**1. Database.** On Windows with PostgreSQL installed, this starts a separate cluster on port 5433.
It does not touch your existing PostgreSQL service and needs no password:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev-db.ps1 start   # or: stop, status
```

With any other PostgreSQL, create the databases `performance_tracker` and
`performance_tracker_test`, and set their addresses in the next steps.

**2. API**, on http://localhost:8000 (interactive documentation at `/docs`):

```powershell
python -m venv .venv
.venv\Scripts\pip install -r backend\requirements-dev.txt
copy backend\.env.example backend\.env      # then set JWT_SECRET
cd backend
..\.venv\Scripts\python -m alembic upgrade head
..\.venv\Scripts\python -m uvicorn app.main:app --reload
```

**3. Web**, in a second terminal, on http://localhost:5173:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and create an account.

### With Docker

```powershell
copy .env.example .env      # then set POSTGRES_PASSWORD and JWT_SECRET
docker compose up --build
```

The application is on http://localhost:8080. Migrations run automatically.

## Configuration

`backend/.env` for local development:

| Variable | Required | Meaning |
|---|---|---|
| `DATABASE_URL` | yes | `postgresql+psycopg2://user:password@host:port/name` |
| `JWT_SECRET` | yes | Signs sessions, 32 characters or more |
| `ACCESS_TOKEN_MINUTES` | no | Session length, 7 days by default |
| `COOKIE_SECURE` | no | `true` by default. `false` only for plain HTTP on localhost |
| `CORS_ORIGINS` | no | Only if the web app is served from another origin |

## Development

| Task | Command | From |
|---|---|---|
| Backend tests | `..\.venv\Scripts\python -m pytest` | `backend` |
| Lint and format | `..\.venv\Scripts\python -m ruff check .` and `ruff format .` | `backend` |
| New migration | `..\.venv\Scripts\python -m alembic revision --autogenerate -m "..."` | `backend` |
| Frontend tests | `npm test` | `frontend` |
| Lint, format, build | `npm run lint`, `npm run format`, `npm run build` | `frontend` |
| Regenerate API types | `.venv\Scripts\python scripts\export-openapi.py`, then `npm run gen:api` in `frontend` | root |

Backend tests run on a real PostgreSQL database, built by the real migrations, and every test is
rolled back. They use `performance_tracker_test` on port 5433 unless `TEST_DATABASE_URL` is set,
and refuse any database whose name does not end in `_test`.

## Project status

Version 1 is functional: everything under *Features* is implemented and covered by the checks
described in the [development log](docs/DEVELOPMENT_LOG.md), which also lists what remains.

### Roadmap

- Password reset by email, then email or push reminders.
- Several sessions of one habit on the same day.
- Export of all raw data.
- AI module: questions in plain language, recommendations, trend detection and prediction. The
  architecture is prepared for it, but nothing of it exists yet.
