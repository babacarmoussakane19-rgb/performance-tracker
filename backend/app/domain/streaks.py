"""Streaks, always recomputed from history.

A streak counts consecutive *units*. Fixed plans use scheduled days; flexible plans
use ISO weeks, because "four times a week" can only be kept or broken by a week.

    met      the target was reached: the streak grows
    missed   the unit is over and the target was not reached: the streak breaks
    neutral  still open (today, this week) or only partly planned: no effect

Non-scheduled and paused days produce no unit at all. Moving a habit between daily
and weekly cadence starts a new streak, since days and weeks cannot be added up.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from app.domain.calendar import DateRange, week_of
from app.domain.history import EPSILON, Cadence, HabitHistory, Plan


@dataclass(frozen=True)
class StreakUnit:
    cadence: Cadence
    period: DateRange
    state: Literal["met", "missed", "neutral"]
    # Day on which the target was reached.
    met_on: date | None = None


@dataclass(frozen=True)
class StreakSummary:
    current: int
    longest: int
    cadence: Cadence
    successful_days: int
    missed: int


def streak_units(habit: HabitHistory, today: date, since: date | None = None) -> list[StreakUnit]:
    """Chronological units from ``since`` (default: the habit's start) to today."""
    units: list[StreakUnit] = []
    flexible_weeks: dict[date, list[tuple[date, Plan]]] = {}

    for day in DateRange(max(habit.start_date, since or habit.start_date), today):
        plan = habit.plan_on(day)
        if plan is None:
            continue
        if plan.is_flexible:
            flexible_weeks.setdefault(week_of(day).start, []).append((day, plan))
        elif plan.is_due_on(day):
            met = plan.is_met_by(habit.value_on(day))
            state = "met" if met else "neutral" if day == today else "missed"
            units.append(StreakUnit("day", DateRange(day, day), state, day if met else None))

    units += [_week_unit(habit, days, today) for days in flexible_weeks.values()]
    return sorted(units, key=lambda unit: unit.period.end)


def _week_unit(habit: HabitHistory, days: list[tuple[date, Plan]], today: date) -> StreakUnit:
    # If the plan changed mid-week, the latest version decides.
    plan = days[-1][1]
    period = DateRange(days[0][0], days[-1][0])
    weekly_total = plan.frequency == "weekly_total"
    needed = plan.target * plan.threshold if weekly_total else plan.times_per_week

    progress = 0.0
    for day, day_plan in days:
        value = habit.value_on(day)
        progress += value if weekly_total else day_plan.is_met_by(value)
        if progress + EPSILON >= needed:
            return StreakUnit("week", period, "met", day)

    is_over = week_of(period.start).end < today
    fully_planned = len(days) == 7
    return StreakUnit("week", period, "missed" if is_over and fully_planned else "neutral")


def running_streaks(units: Iterable[StreakUnit]) -> list[tuple[StreakUnit, int]]:
    """Streak length after each unit."""
    result: list[tuple[StreakUnit, int]] = []
    length = 0
    cadence: Cadence | None = None
    for unit in units:
        if unit.cadence != cadence:
            length, cadence = 0, unit.cadence
        if unit.state == "met":
            length += 1
        elif unit.state == "missed":
            length = 0
        result.append((unit, length))
    return result


def summarise_streaks(habit: HabitHistory, today: date) -> StreakSummary:
    units = streak_units(habit, today)
    cadence: Cadence = habit.plans[-1].cadence if habit.plans else "day"
    runs = [(unit, length) for unit, length in running_streaks(units) if unit.cadence == cadence]
    return StreakSummary(
        current=runs[-1][1] if runs and units[-1].cadence == cadence else 0,
        longest=max((length for _, length in runs), default=0),
        cadence=cadence,
        successful_days=sum(habit.is_successful_day(day) for day in habit.entries),
        missed=sum(unit.state == "missed" for unit in units),
    )


def activity_streak(habits: list[HabitHistory], today: date) -> tuple[int, int]:
    """(current, longest) run of days with at least one successful habit.

    A day on which no habit was compulsory and nothing was logged is skipped.
    """
    if not habits:
        return 0, 0
    current = longest = 0
    for day in DateRange(min(habit.start_date for habit in habits), today):
        if any(habit.is_successful_day(day) for habit in habits):
            current += 1
            longest = max(longest, current)
            continue
        due = any((plan := habit.plan_on(day)) and plan.is_due_on(day) for habit in habits)
        # A habit that is only flexible allows rest days, but a whole idle week is a break.
        idle_week = not due and not any(
            habit.is_successful_day(day - timedelta(days=offset))
            for habit in habits
            for offset in range(1, 7)
        )
        if day != today and (due or idle_week):
            current = 0
    return current, longest
