"""Deterministic insights: each rule states a fact computed from entries.

Rules stay silent when there is too little data. An insight that relates two habits
is marked ``association`` and says explicitly that it does not prove a cause.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import fmean, stdev
from typing import Literal

from app.domain.analytics import compare
from app.domain.calendar import DateRange, preceding_range, week_of
from app.domain.history import HabitHistory
from app.domain.scoring import score_habit, summarise_day
from app.domain.streaks import streak_units, summarise_streaks

Tone = Literal["positive", "attention", "neutral"]
Kind = Literal["consistency", "habit", "streak", "target", "rhythm", "association"]

MAX_INSIGHTS = 8
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@dataclass(frozen=True)
class Insight:
    kind: Kind
    tone: Tone
    title: str
    detail: str
    priority: int
    habit_id: int | None = None


def last_days(count: int, today: date) -> DateRange:
    """The ``count`` complete days before today."""
    return DateRange(today - timedelta(days=count), today - timedelta(days=1))


def generate_insights(habits: list[HabitHistory], today: date) -> list[Insight]:
    active = [habit for habit in habits if habit.is_active]
    found = [
        *_consistency_change(habits, today),
        *_weakest_weekday(habits, today),
        *_associations(active, today),
    ]
    for habit in active:
        found += _streak(habit, today)
        found += _below_target(habit, today)
        found += _strong_week(habit, today)
        found += _average_change(habit, today)
    return sorted(found, key=lambda insight: insight.priority)[:MAX_INSIGHTS]


def _consistency_change(habits: list[HabitHistory], today: date) -> Iterator[Insight]:
    week = last_days(7, today)
    result = compare(habits, week, preceding_range(week), today)
    delta = result.completion_delta
    if not result.available or delta is None or abs(delta) < 5:
        return
    improved = delta > 0
    yield Insight(
        kind="consistency",
        tone="positive" if improved else "attention",
        title=f"Completion is {'up' if improved else 'down'} {abs(delta):.0f} points",
        detail=(
            f"Over the last 7 full days you went from "
            f"{result.previous_score.completion_rate:.0f}% to "
            f"{(result.previous_score.completion_rate or 0) + delta:.0f}%."
        ),
        priority=10,
    )


def _streak(habit: HabitHistory, today: date) -> Iterator[Insight]:
    streak = summarise_streaks(habit, today)
    units = streak_units(habit, today)
    open_now = bool(units) and units[-1].state == "neutral" and units[-1].period.end == today
    if streak.cadence == "day" and streak.current >= 3 and open_now:
        yield Insight(
            "streak",
            "neutral",
            f"{habit.name}: day {streak.current + 1} is waiting",
            f"Complete it today to extend your {streak.current}-day streak.",
            20,
            habit.id,
        )
    elif streak.current >= 7 and streak.current == streak.longest and streak.missed:
        yield Insight(
            "streak",
            "positive",
            f"{habit.name}: best streak so far",
            f"{streak.current} {streak.cadence}s in a row, your longest on record.",
            25,
            habit.id,
        )


def _below_target(habit: HabitHistory, today: date) -> Iterator[Insight]:
    period = last_days(28, today)
    plan = habit.plan_on(today)
    if plan is None or sum(habit.plan_on(day) == plan for day in period) < 14:
        return
    score = score_habit(habit, period, today)
    if score.completion_rate is None or score.completion_rate >= 70:
        return
    if plan.frequency == "times_per_week":
        planned_days = sum(habit.plan_on(day) == plan for day in period)
        average = (
            7
            * sum(habit.is_successful_day(day) for day in period if habit.plan_on(day) == plan)
            / planned_days
        )
        detail = (
            f"You average {average:.1f} sessions a week over the last {planned_days} days, "
            f"for a target of {plan.times_per_week}."
        )
    else:
        detail = (
            f"{score.completion_rate:.0f}% of the target reached over the last 28 days. "
            "A smaller target or fewer days may be easier to keep."
        )
    yield Insight("target", "attention", f"{habit.name} is below its target", detail, 30, habit.id)


def _strong_week(habit: HabitHistory, today: date) -> Iterator[Insight]:
    week = week_of(today).clip(habit.start_date, today)
    done = sum(habit.is_successful_day(day) for day in week)
    if done >= 5:
        yield Insight(
            "habit",
            "positive",
            f"{habit.name}: {done} days this week",
            f"Target reached on {done} of the {len(week)} days since Monday.",
            40,
            habit.id,
        )


def _average_change(habit: HabitHistory, today: date) -> Iterator[Insight]:
    if habit.habit_type == "boolean":
        return
    recent = last_days(30, today)
    now = [habit.value_on(day) for day in recent if habit.value_on(day) > 0]
    before = [habit.value_on(d) for d in preceding_range(recent) if habit.value_on(d) > 0]
    if min(len(now), len(before)) < 5:
        return
    change = 100 * (fmean(now) / fmean(before) - 1)
    if abs(change) < 10:
        return
    unit = f" {habit.unit}" if habit.unit else ""
    yield Insight(
        "habit",
        "positive" if change > 0 else "neutral",
        f"{habit.name}: average {'up' if change > 0 else 'down'} {abs(change):.0f}%",
        f"{fmean(now):.1f}{unit} per logged day over the last 30 days, "
        f"against {fmean(before):.1f}{unit} over the 30 days before.",
        50,
        habit.id,
    )


def _weakest_weekday(habits: list[HabitHistory], today: date) -> Iterator[Insight]:
    rates: dict[int, list[float]] = {weekday: [] for weekday in range(7)}
    for day in last_days(84, today):
        rate = summarise_day(habits, day).completion_rate
        if rate is not None:
            rates[day.weekday()].append(rate)
    if any(len(values) < 4 for values in rates.values()):
        return
    averages = {weekday: fmean(values) for weekday, values in rates.items()}
    weakest = min(averages, key=lambda weekday: averages[weekday])
    others = fmean(average for weekday, average in averages.items() if weekday != weakest)
    if others - averages[weakest] >= 15:
        yield Insight(
            "rhythm",
            "neutral",
            f"{WEEKDAYS[weakest]} is your hardest day",
            f"You complete {averages[weakest]:.0f}% on average, "
            f"against {others:.0f}% on the other days.",
            60,
        )


def _associations(habits: list[HabitHistory], today: date) -> Iterator[Insight]:
    """Compare a rating on days another habit was done with days it was not."""
    period = last_days(90, today)
    best: tuple[float, Insight] | None = None
    for outcome in (habit for habit in habits if habit.habit_type == "rating"):
        for factor in habits:
            if factor.id == outcome.id:
                continue
            with_factor, without = [], []
            for day in period:
                if outcome.value_on(day) <= 0 or factor.plan_on(day) is None:
                    continue
                done = factor.is_successful_day(day)
                (with_factor if done else without).append(outcome.value_on(day))
            if min(len(with_factor), len(without)) < 8:
                continue
            gap = fmean(with_factor) - fmean(without)
            spread = ((stdev(with_factor) ** 2 + stdev(without) ** 2) / 2) ** 0.5
            effect = abs(gap) / spread if spread else 0.0
            # 0.8 is the usual bar for a large effect; weaker gaps are mostly noise.
            if abs(gap) < 0.5 or effect < 0.8 or (best and effect <= best[0]):
                continue
            insight = Insight(
                "association",
                "neutral",
                f"{outcome.name} is {'higher' if gap > 0 else 'lower'} on {factor.name} days",
                f"{fmean(with_factor):.1f} on average over {len(with_factor)} days with it, "
                f"{fmean(without):.1f} over {len(without)} days without. The two go together "
                "in your data; that does not show one causes the other.",
                35,
                outcome.id,
            )
            best = (effect, insight)
    if best:
        yield best[1]
