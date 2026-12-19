"""Maps domain results to API schemas."""

from app.domain.analytics import Comparison, HabitScore, Overview, WeekScore
from app.domain.calendar import DateRange
from app.domain.scoring import Score
from app.schemas.analytics import (
    CategoryScoreRead,
    ComparisonRead,
    HabitScoreRead,
    OverviewRead,
    ScoreRead,
    WeekScoreRead,
)
from app.schemas.common import Period
from app.schemas.habit import StreakRead
from app.schemas.tracking import DaySummaryRead


def period(value: DateRange) -> Period:
    return Period(start=value.start, end=value.end)


def score(value: Score) -> ScoreRead:
    return ScoreRead(
        expected=round(value.expected, 1),
        successes=round(value.successes, 1),
        completion_rate=value.completion_rate,
        consistency=value.consistency,
        performance=value.performance,
    )


def habit_score(item: HabitScore) -> HabitScoreRead:
    return HabitScoreRead(
        habit_id=item.habit.id,
        name=item.habit.name,
        icon=item.habit.icon,
        color=item.habit.color,  # type: ignore[arg-type]
        score=score(item.score),
        minutes=item.minutes,
        streak=StreakRead.model_validate(item.streak),
    )


def week_score(item: WeekScore) -> WeekScoreRead:
    return WeekScoreRead(period=period(item.period), score=score(item.score), minutes=item.minutes)


def comparison(value: Comparison) -> ComparisonRead:
    return ComparisonRead(
        available=value.available,
        reason=value.reason,
        previous=period(value.previous) if value.previous else None,
        previous_score=score(value.previous_score),
        previous_minutes=value.previous_minutes,
        completion_delta=value.completion_delta,
        performance_delta=value.performance_delta,
        minutes_delta=value.minutes_delta,
    )


def overview(value: Overview) -> OverviewRead:
    return OverviewRead(
        period=period(value.period),
        score=score(value.score),
        minutes=value.minutes,
        entries=value.entries,
        days=[DaySummaryRead.model_validate(day) for day in value.days],
        weeks=[week_score(week) for week in value.weeks],
        categories=[
            CategoryScoreRead(
                name=category.name,
                color=category.color,  # type: ignore[arg-type]
                score=score(category.score),
                minutes=category.minutes,
            )
            for category in value.categories
        ],
        habits=[habit_score(item) for item in value.habits],
        trend=value.trend,
        comparison=comparison(value.comparison),
    )
