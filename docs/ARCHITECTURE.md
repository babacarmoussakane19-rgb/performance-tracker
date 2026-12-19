# Architecture

```
React (frontend/src)
   │  same origin, /api, httpOnly cookie
   ▼
app/api        HTTP only: parameters, status codes, the current user
   ▼
app/services   use cases: load, check ownership and rules, save, map to schemas
   ▼                         │
app/domain     pure rules    app/models   SQLAlchemy tables
(no DB, no HTTP, no clock)   app/schemas  Pydantic inputs and outputs
```

`app/domain` receives plain dataclasses and "today" as arguments. All scoring, streaks, goals and
insights live there, which is why they can be tested directly, and why other consumers can reuse
them.

The frontend's types are generated from the API schema (`frontend/openapi.json`), and CI fails if
they drift apart.

## Business rules

### Scores

| Term | Definition |
|---|---|
| Expected | Occurrences the schedule asked for |
| Completion rate | Share achieved, counting partial progress and capped at 100% per occurrence |
| Consistency | Share of occurrences that reached the habit's completion threshold |
| Performance | 60% completion rate + 40% consistency |

- The threshold is set per habit, 100% by default. With 75%, 45 of 60 minutes keeps a streak.
- **Nothing scheduled is not 0%.** The rate is `null` and shows as a dash.
- **Today only counts once the habit is done**, except in figures about today itself.
- "Several times a week" and "total per week" are judged over seven-day windows, pro rata to the
  days elapsed. On a single day they count only if something was logged. Extra sessions in one week
  never make up for another.
- Comparisons need at least 3 tracked days in the current period, and half of the previous one. A
  period in progress is compared with the same number of days of the previous period. Differences in
  *time* also need the previous period to be tracked in full, since a sum over fewer days always
  looks smaller.

### Streaks

Computed from entries on every read and never stored. Units are scheduled days, or ISO weeks for
flexible schedules.

- A missed unit breaks the streak. Days off and paused periods produce no unit.
- Today, the current week, and weeks that were only partly planned cannot break a streak.
- Changing between a daily and a weekly rhythm starts a new streak: days and weeks do not add up.
- "Today" is the calendar date in the user's timezone. Entries carry a date, not a timestamp, so
  clock changes have no effect.

### Goals

Progress is cumulative and derived from entries. A streak goal keeps its best streak, so breaking
the streak later does not undo an achievement. Milestone dates are derived the same way.

## Database

| Table | Notes |
|---|---|
| `users` | Lower-case unique email. `token_version` revokes sessions when incremented |
| `habit_categories` | Unique name per user. Deleting one keeps its habits |
| `habits` | What is measured: type, unit, appearance, reminder |
| `habit_schedules` | **Versioned plan**: frequency, target, threshold, from a date onwards |
| `habit_entries` | One value per habit and date (unique constraint) |
| `goals`, `milestones` | Targets only, never progress. A goal belongs to its habit's owner |
| `reports` | JSONB snapshots of finished periods, unique per user, type and start |

Decisions worth knowing:

- **Schedules are versions, not columns of `habits`.** Raising a target from 10 to 20 pages must not
  turn last month's successes into failures. Each day is scored with the plan in force on that day.
  Archiving adds a paused version, so a pause is part of history too.
- **Types and frequencies are text with CHECK constraints**, not PostgreSQL enums: adding one is a
  simple migration.
- **Reports need no scheduler.** They are generated the first time they are requested. Any change to
  the history deletes the snapshots it could affect, and they are rebuilt on the next read.
- **All entries of a user are loaded to compute statistics.** It keeps one implementation of the
  rules, in Python. With 590 entries the dashboard answers in about 60 ms. If histories grow to tens
  of thousands of entries, the first step is to limit the loaded range and cache streaks.
- Pandas and NumPy were considered and left out: these volumes do not need them.

## Security

- Argon2id hashes. Unknown emails take as long to reject as wrong passwords.
- The browser holds its JWT in an httpOnly, `SameSite=Lax` cookie: scripts cannot read it and other
  sites cannot use it to write. API clients can use a bearer token from `/api/auth/token`.
- Every query filters on the current user. Someone else's resource answers 404, like one that does
  not exist. A test walks the API schema, so a new route without authentication fails the build.
- nginx sends a strict Content-Security-Policy.

## Adding the AI module

`app/domain` already offers what it would need: typed histories, scores, trends and insights, free
of any framework. Two extension points are planned:

1. **Insights.** `generate_insights` returns `Insight` objects. A second producer can return the same
   type and be merged in `app/services/analytics.py`, without changing the API or the interface.
2. **Questions in plain language.** A new service can expose the functions of `app/services` as
   read-only tools. Each takes the current user, so isolation holds whatever a model asks for.

Figures should keep coming from `app/domain`, with a model only choosing and wording them.
