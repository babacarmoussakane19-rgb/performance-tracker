"""Aggregations over a date range, and honest comparisons between ranges."""

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Literal

from app.domain.calendar import DateRange, preceding_range, week_of
from app.domain.history import HabitHistory
from app.domain.scoring import DaySummary, Score, score_habit, summarise_day, total
from app.domain.streaks import StreakSummary, summarise_streaks

MIN_DAYS_TO_COMPARE = 3
MIN_DAYS_FOR_TREND = 14
TREND_POINTS = 5.0

Trend = Literal["improving", "declining", "stable"]


@dataclass(frozen=True)
class HabitScore:
    habit: HabitHistory
    score: Score
    minutes: float
    streak: StreakSummary


@dataclass(frozen=True)
class CategoryScore:
    name: str
    color: str
    score: Score
    minutes: float


@dataclass(frozen=True)
class WeekScore:
    period: DateRange
    score: Score
    minutes: float


@dataclass(frozen=True)
class Comparison:
    """Difference with an earlier range, or the reason there is none."""

    available: bool
    reason: str = ""
    previous: DateRange | None = None
    previous_score: Score = field(default_factory=Score)
    previous_minutes: float = 0.0
    completion_delta: float | None = None
    performance_delta: float | None = None
    minutes_delta: float | None = None


@dataclass(frozen=True)
class Overview:
    period: DateRange
    score: Score
    minutes: float
    entries: int
    days: list[DaySummary]
    weeks: list[WeekScore]
    categories: list[CategoryScore]
    habits: list[HabitScore]  # best first
    trend: Trend | None
    comparison: Comparison


def minutes_in(habit: HabitHistory, period: DateRange) -> float:
    return sum(habit.minutes_on(day) for day in habit.entries if period.start <= day <= period.end)


def entries_in(habits: list[HabitHistory], period: DateRange) -> int:
    return sum(
        period.start <= day <= period.end and value > 0
        for habit in habits
        for day, value in habit.entries.items()
    )


def tracked_days(habits: list[HabitHistory], period: DateRange, today: date) -> int:
    """Days on which the user was really using the tracker.

    Starts at the first entry: a back-dated habit nobody logged is not history.
    """
    first_entry = min((day for habit in habits for day in habit.entries), default=None)
    if first_entry is None:
        return 0
    return sum(
        any(habit.plan_on(day) for habit in habits) for day in period.clip(first_entry, today)
    )


def compare(
    habits: list[HabitHistory], current: DateRange, previous: DateRange, today: date
) -> Comparison:
    """Compare like with like.

    While the current period is in progress, only the same number of days is taken
    from the previous one. Without enough tracked days on both sides, no figure is
    produced at all.
    """
    elapsed = current.clip(current.start, today)
    if len(elapsed) < len(current):
        previous = previous.clip(previous.start, previous.start + timedelta(days=len(elapsed) - 1))
    if tracked_days(habits, elapsed, today) < min(MIN_DAYS_TO_COMPARE, len(current)):
        return Comparison(False, "Not enough days tracked in this period yet.")
    needed = min(len(previous), max(MIN_DAYS_TO_COMPARE, math.ceil(len(previous) / 2)))
    tracked_before = tracked_days(habits, previous, today)
    if tracked_before < needed:
        return Comparison(False, "Not enough history before this period to compare.")

    now = total(score_habit(habit, elapsed, today) for habit in habits)
    before = total(score_habit(habit, previous, today) for habit in habits)
    if now.completion_rate is None or before.completion_rate is None:
        return Comparison(False, "Nothing was scheduled in one of the two periods.")
    assert now.performance is not None and before.performance is not None

    minutes_before = sum(minutes_in(habit, previous) for habit in habits)
    minutes_now = sum(minutes_in(habit, elapsed) for habit in habits)
    return Comparison(
        available=True,
        previous=previous,
        previous_score=before,
        previous_minutes=minutes_before,
        completion_delta=round(now.completion_rate - before.completion_rate, 1),
        performance_delta=round(now.performance - before.performance, 1),
        # A sum, unlike a rate, only compares if the whole earlier period was tracked.
        minutes_delta=(
            round(minutes_now - minutes_before, 1) if tracked_before == len(previous) else None
        ),
    )


def detect_trend(days: list[DaySummary]) -> Trend | None:
    """Average of the second half of the range against the first half."""
    rates = [day.completion_rate for day in days if day.completion_rate is not None]
    if len(rates) < MIN_DAYS_FOR_TREND:
        return None
    middle = len(rates) // 2
    change = sum(rates[middle:]) / (len(rates) - middle) - sum(rates[:middle]) / middle
    if change >= TREND_POINTS:
        return "improving"
    return "declining" if change <= -TREND_POINTS else "stable"


def build_overview(
    habits: list[HabitHistory],
    period: DateRange,
    today: date,
    previous: DateRange | None = None,
) -> Overview:
    elapsed = period.clip(period.start, today)
    ranked = [
        HabitScore(
            habit=habit,
            score=score_habit(habit, elapsed, today),
            minutes=minutes_in(habit, elapsed),
            streak=summarise_streaks(habit, today),
        )
        for habit in habits
    ]
    ranked = [item for item in ranked if item.score.expected > 0]
    ranked.sort(key=lambda item: (-(item.score.performance or 0), item.habit.name.lower()))

    days = [summarise_day(habits, day) for day in elapsed]
    # An unfinished today would look like a collapse at the end of every trend.
    finished_days = [day for day in days if day.day < today]
    return Overview(
        period=period,
        score=total(item.score for item in ranked),
        minutes=sum(day.minutes for day in days),
        entries=entries_in(habits, elapsed),
        days=days,
        weeks=_by_week(habits, elapsed, today),
        categories=_by_category(ranked),
        habits=ranked,
        trend=detect_trend(finished_days),
        comparison=compare(habits, period, previous or preceding_range(period), today),
    )


def _by_category(items: list[HabitScore]) -> list[CategoryScore]:
    groups: dict[tuple[str, str], list[HabitScore]] = defaultdict(list)
    for item in items:
        key = (item.habit.category_name or "Uncategorised", item.habit.category_color or "slate")
        groups[key].append(item)
    categories = [
        CategoryScore(
            name=name,
            color=color,
            score=total(item.score for item in members),
            minutes=sum(item.minutes for item in members),
        )
        for (name, color), members in groups.items()
    ]
    return sorted(categories, key=lambda category: -(category.score.completion_rate or 0))


def _by_week(habits: list[HabitHistory], period: DateRange, today: date) -> list[WeekScore]:
    weeks: list[WeekScore] = []
    start = period.start
    while start <= period.end:
        week = DateRange(start, min(week_of(start).end, period.end))
        weeks.append(
            WeekScore(
                period=week,
                score=total(score_habit(habit, week, today) for habit in habits),
                minutes=sum(minutes_in(habit, week) for habit in habits),
            )
        )
        start = week.end + timedelta(days=1)
    return weeks
