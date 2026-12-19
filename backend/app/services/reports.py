"""Weekly and monthly reports.

Reports of finished periods are generated the first time they are requested and kept
as snapshots, so no scheduler is needed. Any change to the history they describe
deletes them (see ``discard_reports_from``) and they are rebuilt on the next read.
"""

from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.domain.analytics import Overview, build_overview
from app.domain.calendar import DateRange, PeriodType, period_of, previous_period
from app.domain.goals import evaluate_goal
from app.domain.history import HabitHistory
from app.domain.scoring import score_habit, total
from app.models import Goal, Habit, Report, User
from app.schemas.analytics import (
    GoalSnapshot,
    PeriodPoint,
    ReportPayload,
    ReportRead,
    ReportSummary,
)
from app.schemas.common import Period
from app.services import presenters
from app.services.clock import today_for
from app.services.histories import load_histories, to_goal_spec

MAX_REPORTS = 12
EVOLUTION_PERIODS = 6
GOOD_PERFORMANCE = 80
WEAK_PERFORMANCE = 70


def discard_reports_from(db: Session, user: User, day: date) -> None:
    """Drop snapshots that may depend on ``day``: its own period and all later ones,
    which compare themselves with it. The caller commits."""
    db.execute(delete(Report).where(Report.user_id == user.id, Report.period_end >= day))


def list_reports(db: Session, user: User, period_type: PeriodType) -> list[ReportSummary]:
    _generate_missing(db, user, period_type)
    reports = db.scalars(
        select(Report)
        .where(Report.user_id == user.id, Report.period_type == period_type)
        .order_by(Report.period_start.desc())
    )
    result = []
    for report in reports:
        overview = ReportPayload.model_validate(report.payload).overview
        result.append(
            ReportSummary(
                id=report.id,
                period_type=period_type,
                period=Period(start=report.period_start, end=report.period_end),
                performance=overview.score.performance,
                completion_rate=overview.score.completion_rate,
                performance_delta=overview.comparison.performance_delta,
                minutes=overview.minutes,
            )
        )
    return result


def get_report(db: Session, user: User, report_id: int) -> ReportRead:
    report = db.scalar(select(Report).where(Report.id == report_id, Report.user_id == user.id))
    if report is None:
        raise NotFoundError("Report not found. It may have been regenerated after an edit.")
    return ReportRead(
        id=report.id,
        period_type=report.period_type,  # type: ignore[arg-type]
        period=Period(start=report.period_start, end=report.period_end),
        in_progress=False,
        payload=ReportPayload.model_validate(report.payload),
    )


def preview_current(db: Session, user: User, period_type: PeriodType) -> ReportRead:
    """The report of the period in progress, computed live and never stored."""
    today = today_for(user)
    period = period_of(period_type, today)
    habits = load_histories(db, user)
    payload = _build_payload(habits, _goals(db, user), period_type, period, today)
    return ReportRead(
        id=None,
        period_type=period_type,
        period=presenters.period(period),
        in_progress=True,
        payload=payload,
    )


def _generate_missing(db: Session, user: User, period_type: PeriodType) -> None:
    today = today_for(user)
    habits = load_histories(db, user)
    first_entry = min((day for habit in habits.values() for day in habit.entries), default=None)
    if first_entry is None:
        return
    existing = set(
        db.scalars(
            select(Report.period_start).where(
                Report.user_id == user.id, Report.period_type == period_type
            )
        )
    )
    goals = _goals(db, user)
    period = previous_period(period_type, period_of(period_type, today))
    for _ in range(MAX_REPORTS):
        if period.end < first_entry:
            break
        if period.start not in existing:
            payload = _build_payload(habits, goals, period_type, period, today)
            # Two tabs may ask at once: the first one wins, the other is a no-op.
            db.execute(
                insert(Report)
                .values(
                    user_id=user.id,
                    period_type=period_type,
                    period_start=period.start,
                    period_end=period.end,
                    payload=payload.model_dump(mode="json"),
                )
                .on_conflict_do_nothing(index_elements=["user_id", "period_type", "period_start"])
            )
        period = previous_period(period_type, period)
    db.commit()


def _goals(db: Session, user: User) -> list[Goal]:
    return list(
        db.scalars(select(Goal).join(Goal.habit).where(Habit.user_id == user.id).order_by(Goal.id))
    )


def _build_payload(
    habits: dict[int, HabitHistory],
    goals: list[Goal],
    period_type: PeriodType,
    period: DateRange,
    today: date,
) -> ReportPayload:
    everything = list(habits.values())
    overview = build_overview(everything, period, today, previous_period(period_type, period))
    ranked = [presenters.habit_score(item) for item in overview.habits]
    weak = [item for item in ranked if (item.score.performance or 0) < WEAK_PERFORMANCE]
    # Goals are shown as they stood when the period ended.
    as_of = min(today, period.end)
    return ReportPayload(
        overview=presenters.overview(overview),
        best_habits=[item for item in ranked if (item.score.performance or 0) >= GOOD_PERFORMANCE][
            :3
        ],
        needs_attention=weak[::-1][:3],
        highlights=_highlights(overview, period_type),
        goals=[
            GoalSnapshot(
                title=goal.title,
                habit_name=habits[goal.habit_id].name,
                percent=progress.percent,
                status=progress.status,
            )
            for goal in goals
            if goal.start_date <= as_of
            for progress in [evaluate_goal(to_goal_spec(goal), habits[goal.habit_id], as_of)]
        ],
        evolution=_evolution(everything, period_type, period, today),
    )


def _evolution(
    habits: list[HabitHistory], period_type: PeriodType, period: DateRange, today: date
) -> list[PeriodPoint]:
    first_entry = min((day for habit in habits for day in habit.entries), default=today)
    points: list[PeriodPoint] = []
    while len(points) < EVOLUTION_PERIODS and period.end >= first_entry:
        score = total(score_habit(habit, period, today) for habit in habits)
        points.append(
            PeriodPoint(
                period=presenters.period(period),
                performance=score.performance,
                completion_rate=score.completion_rate,
            )
        )
        period = previous_period(period_type, period)
    return points[::-1]


def format_minutes(minutes: float) -> str:
    hours, rest = divmod(round(minutes), 60)
    if not hours:
        return f"{rest} min"
    return f"{hours} h {rest:02d}" if rest else f"{hours} h"


def _highlights(overview: Overview, period_type: PeriodType) -> list[str]:
    """Plain sentences, each one backed by a figure of the report."""
    lines: list[str] = []
    change = overview.comparison
    if change.available and change.performance_delta is not None:
        if abs(change.performance_delta) < 1:
            lines.append(f"Performance is level with the previous {period_type}.")
        else:
            direction = "up" if change.performance_delta > 0 else "down"
            lines.append(
                f"Performance is {direction} {abs(change.performance_delta):.0f} points "
                f"on the previous {period_type}."
            )
        if change.minutes_delta and abs(change.minutes_delta) >= 15:
            more = "more" if change.minutes_delta > 0 else "less"
            lines.append(
                f"{format_minutes(abs(change.minutes_delta))} {more} tracked time than "
                f"the previous {period_type}."
            )
    rated = [day for day in overview.days if day.completion_rate is not None]
    if len(rated) >= 3:
        best = max(rated, key=lambda day: day.completion_rate or 0)
        perfect = sum(day.completion_rate == 100 for day in rated)
        if perfect:
            lines.append(f"{perfect} {'day' if perfect == 1 else 'days'} fully completed.")
        elif best.completion_rate:
            lines.append(f"Best day: {best.day:%A %d %B}, {best.completion_rate:.0f}% completed.")
    idle = sum(day.completion_rate == 0 for day in rated)
    if idle and idle < len(rated):
        lines.append(f"{idle} scheduled {'day' if idle == 1 else 'days'} without any progress.")
    if overview.trend in ("improving", "declining"):
        lines.append(
            f"The second half of the {period_type} was "
            f"{'stronger' if overview.trend == 'improving' else 'weaker'} than the first."
        )
    return lines
