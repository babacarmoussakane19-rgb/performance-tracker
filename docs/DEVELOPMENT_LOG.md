# Development log

## 2026-12-19: version 1

**Starting point.** A FastAPI application with one route (`GET /`, kept), a pinned
`requirements.txt`, and an empty `backend/test` folder (now holding the tests).

**Done**

1. Backend layers, settings, PostgreSQL, the first migration.
2. Accounts and data isolation. Built first rather than at milestone 10, because isolation is risky
   to add afterwards.
3. Habits, versioned schedules, tracking.
4. Scoring, streaks, analytics, goals, insights, reports, PDF.
5. Web application: all pages, both themes, phone layout.
6. Docker, Compose, CI, documentation.

**Checked**

- 116 backend tests on PostgreSQL 17, 9 frontend tests, linters, strict type checking.
- A 14-step scenario in Chrome, on the development server and on the production build served with
  the production Content-Security-Policy: registration, habits, partial tracking, notes, goals,
  editing, archiving, reports, sign-out, account deletion.
- Pages reviewed with generated data on desktop and phone, and partly in the dark theme.
- Migrations applied, reverted and applied again.

**Not checked**

- Docker images and the Compose stack were never built: Docker was not available. The CI job
  `images` does it on the first push.
- The GitHub Actions workflow has not run yet.

**Changes to existing files**

- `requirements.txt` was UTF-16. It is now UTF-8, with the same pins plus the new dependencies. Test
  tools moved to `requirements-dev.txt`.
- Compiled `__pycache__` files are no longer tracked by Git.

**Remaining:** see *Known limits* and *Roadmap* in the README.
