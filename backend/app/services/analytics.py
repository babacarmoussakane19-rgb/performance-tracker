from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, RuleViolationError
from app.domain.analytics import WeekScore, build_overview, compare, entries_in, minutes_in
from app.domain.calendar import (
    DateRange,
    PeriodType,
    period_of,
    preceding_range,
    previous_period,
    week_of,
)
from app.domain.insights import generate_insights
from app.domain.scoring import score_habit, summarise_day
from app.domain.streaks import activity_streak, summarise_streaks
from app.models import User
from app.schemas.analytics import (
    ActivityStreak,
    DashboardRead,
    HabitAnalytics,
    HabitDay,
    InsightRead,
    OverviewRead,
)
from app.schemas.habit import StreakRead
from app.schemas.tracking import DaySummaryRead
from app.services import presenters
from app.services.clock import today_for
from app.services.histories import load_histories
from app.services.tracking import list_history

MAX_RANGE_DAYS = 366
HEATMAP_WEEKS = 26


def check_range(start: date, end: date, today: date) -> DateRange:
    if start > end:
        raise RuleViolationError("The start date must come before the end date.")
    if start > today:
        raise RuleViolationError("This range has not started yet.")
    if (end - start).days >= MAX_RANGE_DAYS:
        raise RuleViolationError("A range cannot exceed one year.")
    return DateRange(start, min(end, today))


def get_dashboard(db: Session, user: User) -> DashboardRead:
    today = today_for(user)
    by_id = load_histories(db, user)
    habits = list(by_id.values())
    week = week_of(today)
    month = DateRange(today - timedelta(days=29), today)
    heatmap = DateRange(week.start - timedelta(weeks=HEATMAP_WEEKS - 1), today)
    last_30_days = build_overview(habits, month, today)
    current, longest = activity_streak(habits, today)

    return DashboardRead(
        today=DaySummaryRead.model_validate(summarise_day(habits, today)),
        active_habits=sum(habit.is_active for habit in habits),
        total_entries=entries_in(habits, DateRange(date.min, today)),
        consistency=presenters.score(last_30_days.score),
        week=presenters.overview(
            build_overview(habits, week, today, previous_period("week", week))
        ),
        last_30_days=presenters.overview(last_30_days),
        activity_streak=ActivityStreak(current=current, longest=longest),
        heatmap=[DaySummaryRead.model_validate(summarise_day(habits, day)) for day in heatmap],
        recent=list_history(db, user, limit=8, histories=by_id),
        insights=[InsightRead.model_validate(i) for i in generate_insights(habits, today)],
    )


def get_insights(db: Session, user: User) -> list[InsightRead]:
    habits = list(load_histories(db, user).values())
    return [InsightRead.model_validate(i) for i in generate_insights(habits, today_for(user))]


def get_overview(db: Session, user: User, start: date, end: date) -> OverviewRead:
    today = today_for(user)
    period = check_range(start, end, today)
    habits = list(load_histories(db, user).values())
    return presenters.overview(build_overview(habits, period, today))


def get_period_overview(
    db: Session, user: User, period_type: PeriodType, day: date | None
) -> OverviewRead:
    today = today_for(user)
    period = period_of(period_type, day or today)
    if period.start > today:
        raise RuleViolationError("This period has not started yet.")
    habits = list(load_histories(db, user).values())
    previous = previous_period(period_type, period)
    return presenters.overview(build_overview(habits, period, today, previous))


def get_habit_analytics(
    db: Session, user: User, habit_id: int, start: date, end: date
) -> HabitAnalytics:
    today = today_for(user)
    period = check_range(start, end, today)
    habit = load_histories(db, user, habit_id).get(habit_id)
    if habit is None:
        raise NotFoundError("Habit not found.")

    days = []
    for day in period:
        plan = habit.plan_on(day)
        days.append(
            HabitDay(
                day=day,
                value=habit.entries.get(day),
                target=plan.target if plan and plan.frequency != "weekly_total" else None,
                is_due=plan is not None and plan.is_due_on(day),
                is_successful=habit.is_successful_day(day),
            )
        )
    weeks = []
    for start_day in period:
        if start_day == period.start or start_day.weekday() == 0:
            week = week_of(start_day).clip(period.start, period.end)
            weeks.append(WeekScore(week, score_habit(habit, week, today), minutes_in(habit, week)))
    values = [day.value for day in days if day.value]
    streak = summarise_streaks(habit, today)
    return HabitAnalytics(
        habit_id=habit.id,
        name=habit.name,
        icon=habit.icon,
        color=habit.color,  # type: ignore[arg-type]
        habit_type=habit.habit_type,  # type: ignore[arg-type]
        unit=habit.unit,
        cadence=streak.cadence,
        period=presenters.period(period),
        score=presenters.score(score_habit(habit, period, today)),
        streak=StreakRead.model_validate(streak),
        average=round(sum(values) / len(values), 2) if values else None,
        maximum=max(values, default=None),
        total=round(sum(values), 2),
        logged_days=len(values),
        minutes=minutes_in(habit, period),
        days=days,
        weeks=[presenters.week_score(week) for week in weeks],
        comparison=presenters.comparison(compare([habit], period, preceding_range(period), today)),
    )
