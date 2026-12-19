"""Goal progress, derived from the habit's history.

Progress is cumulative and never goes down: for streak goals it is the best streak
reached since the goal started, so breaking a streak later does not undo a goal.
"""

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from app.domain.calendar import DateRange, week_of
from app.domain.history import EPSILON, HabitHistory
from app.domain.streaks import running_streaks, streak_units

RECURRING = frozenset({"weekly_sessions", "daily_value"})
MIN_DAYS_TO_PROJECT = 7

GoalStatus = Literal["active", "achieved", "overdue"]


@dataclass(frozen=True)
class GoalSpec:
    goal_type: str
    target_value: float
    target_periods: int | None
    start_date: date
    deadline: date | None

    @property
    def required(self) -> float:
        """The progress value at which the goal is achieved."""
        return float(self.target_periods or 0) if self.is_recurring else self.target_value

    @property
    def is_recurring(self) -> bool:
        return self.goal_type in RECURRING


@dataclass(frozen=True)
class GoalProgress:
    value: float
    required: float
    percent: float
    status: GoalStatus
    achieved_on: date | None
    # Sessions this week, units today or the running streak, for goals that have one.
    current_period_value: float | None
    # Date the goal would be reached at the average pace so far.
    projected_on: date | None
    steps: list[tuple[date, float]]

    def reached_on(self, value: float) -> date | None:
        return next((day for day, amount in self.steps if amount + EPSILON >= value), None)


def evaluate_goal(goal: GoalSpec, habit: HabitHistory, today: date) -> GoalProgress:
    end = min(today, goal.deadline) if goal.deadline else today
    period = DateRange(goal.start_date, end)
    steps = _steps(goal, habit, period)
    value = steps[-1][1] if steps else 0.0
    achieved_on = next((day for day, v in steps if v + EPSILON >= goal.required), None)

    status: GoalStatus = "active"
    if achieved_on:
        status = "achieved"
    elif goal.deadline and goal.deadline < today:
        status = "overdue"

    return GoalProgress(
        value=round(value, 2),
        required=goal.required,
        percent=min(100.0, round(100 * value / goal.required, 1)),
        status=status,
        achieved_on=achieved_on,
        current_period_value=_current_period(goal, habit, today),
        projected_on=_project(goal, value, len(period), today) if status == "active" else None,
        steps=steps,
    )


def _steps(goal: GoalSpec, habit: HabitHistory, period: DateRange) -> list[tuple[date, float]]:
    """Every date on which progress increased, with the new total."""
    entries = sorted((d, v) for d, v in habit.entries.items() if period.start <= d <= period.end)

    if goal.goal_type == "streak":
        best = 0
        steps: list[tuple[date, float]] = []
        units = streak_units(habit, period.end, since=period.start) if len(period) else []
        for unit, length in running_streaks(units):
            if length > best and unit.met_on:
                best = length
                steps.append((unit.met_on, float(best)))
        return steps

    if goal.goal_type == "total_value":
        increments = [(day, value) for day, value in entries if value > 0]
    elif goal.goal_type == "daily_value":
        increments = [(day, 1.0) for day, v in entries if v + EPSILON >= goal.target_value]
    else:
        sessions = [day for day, _ in entries if habit.is_successful_day(day)]
        if goal.goal_type == "weekly_sessions":
            per_week: dict[date, list[date]] = defaultdict(list)
            for day in sessions:
                per_week[week_of(day).start].append(day)
            needed = math.ceil(goal.target_value)
            increments = [
                (days[needed - 1], 1.0) for days in per_week.values() if len(days) >= needed
            ]
        else:
            increments = [(day, 1.0) for day in sessions]

    running = 0.0
    result: list[tuple[date, float]] = []
    for day, amount in increments:
        running += amount
        result.append((day, running))
    return result


def _current_period(goal: GoalSpec, habit: HabitHistory, today: date) -> float | None:
    if goal.goal_type == "weekly_sessions":
        days = week_of(today).clip(goal.start_date, today)
        return float(sum(habit.is_successful_day(day) for day in days))
    if goal.goal_type == "daily_value":
        return habit.value_on(today)
    if goal.goal_type == "streak":
        runs = running_streaks(streak_units(habit, today, since=goal.start_date))
        return float(runs[-1][1]) if runs else 0.0
    return None


def _project(goal: GoalSpec, value: float, elapsed_days: int, today: date) -> date | None:
    if goal.goal_type == "streak" or value <= 0 or elapsed_days < MIN_DAYS_TO_PROJECT:
        return None
    days_left = math.ceil((goal.required - value) * elapsed_days / value)
    # Beyond ten years the estimate says nothing useful.
    return today + timedelta(days=days_left) if days_left <= 3650 else None
