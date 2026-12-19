"""Turns entries into comparable scores.

Vocabulary
    expected   occurrences the plan asked for
    credit     occurrences earned, counting partial completion (45 of 60 min = 0.75)
    successes  occurrences that reached the habit's completion threshold

    completion rate    = credit / expected
    consistency        = successes / expected
    performance score  = 60% completion rate + 40% consistency

Rules
    * Fixed plans (daily, weekdays) expect one occurrence per scheduled day.
    * Flexible plans are judged over seven-day windows, pro rata to the days elapsed:
      four sessions a week expects 4 over a full week and about 1.7 by Wednesday.
      Extra sessions never compensate for another week.
    * Today is left out until the habit is done, so nobody is penalised at 8 a.m.
    * Days before the habit started, and days while it was paused, expect nothing.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from app.domain.calendar import DateRange
from app.domain.history import EPSILON, HabitHistory

COMPLETION_WEIGHT = 0.6
CONSISTENCY_WEIGHT = 0.4


@dataclass(frozen=True)
class Score:
    expected: float = 0.0
    credit: float = 0.0
    successes: float = 0.0

    def __add__(self, other: "Score") -> "Score":
        return Score(
            self.expected + other.expected,
            self.credit + other.credit,
            self.successes + other.successes,
        )

    @property
    def completion_rate(self) -> float | None:
        """Percentage, or None when nothing was expected. None is not zero."""
        return _percent(self.credit, self.expected)

    @property
    def consistency(self) -> float | None:
        return _percent(self.successes, self.expected)

    @property
    def performance(self) -> float | None:
        if self.completion_rate is None or self.consistency is None:
            return None
        return round(
            COMPLETION_WEIGHT * self.completion_rate + CONSISTENCY_WEIGHT * self.consistency, 1
        )


def _percent(part: float, whole: float) -> float | None:
    return round(100 * part / whole, 1) if whole > EPSILON else None


def total(scores: Iterable[Score]) -> Score:
    return sum(scores, Score())


def score_habit(habit: HabitHistory, period: DateRange, today: date) -> Score:
    period = period.clip(period.start, today)
    return _score_fixed(habit, period, today) + _score_flexible(habit, period, today)


def _score_fixed(habit: HabitHistory, period: DateRange, today: date) -> Score:
    expected = credit = successes = 0.0
    for day in period:
        plan = habit.plan_on(day)
        if plan is None or not plan.is_due_on(day):
            continue
        value = habit.value_on(day)
        met = plan.is_met_by(value)
        if day == today and not met:
            continue
        expected += 1
        credit += plan.ratio(value)
        successes += met
    return Score(expected, credit, successes)


def _score_flexible(habit: HabitHistory, period: DateRange, today: date) -> Score:
    score = Score()
    # Windows are anchored on the end of the period, so an ISO week is one window.
    window_end = period.end
    while window_end >= period.start:
        window = DateRange(max(period.start, window_end - timedelta(days=6)), window_end)
        score += _score_sessions(habit, window, today)
        score += _score_weekly_total(habit, window, today)
        window_end = window.start - timedelta(days=1)
    return score


def _score_sessions(habit: HabitHistory, window: DateRange, today: date) -> Score:
    expected = credit = successes = 0.0
    for day in window:
        plan = habit.plan_on(day)
        if plan is None or plan.frequency != "times_per_week":
            continue
        value = habit.value_on(day)
        credit += plan.ratio(value)
        successes += plan.is_met_by(value)
        if day != today or value > 0:
            expected += plan.times_per_week / 7
    return Score(expected, min(expected, credit), min(expected, successes))


def _score_weekly_total(habit: HabitHistory, window: DateRange, today: date) -> Score:
    expected = progress = 0.0
    threshold = 1.0
    for day in window:
        plan = habit.plan_on(day)
        if plan is None or plan.frequency != "weekly_total":
            continue
        value = habit.value_on(day)
        progress += value / plan.target
        threshold = plan.threshold
        if day != today or value > 0:
            expected += 1 / 7
    met = expected > 0 and progress + EPSILON >= expected * threshold
    return Score(expected, min(expected, progress), expected if met else 0.0)


@dataclass(frozen=True)
class DaySummary:
    day: date
    scheduled: int
    completed: int
    completion_rate: float | None
    minutes: float


def score_day(habit: HabitHistory, day: date) -> Score:
    """A habit's contribution to a single day, today included as it stands.

    Flexible habits only count on days they were logged: not training on Tuesday
    is not a failure when the plan is "four times a week". Under a weekly total the
    day is compared with one seventh of the target.
    """
    plan = habit.plan_on(day)
    if plan is None:
        return Score()
    value = habit.value_on(day)
    if not (plan.is_due_on(day) or (plan.is_flexible and value > 0)):
        return Score()
    if plan.frequency == "weekly_total":
        return Score(1, min(1.0, value * 7 / plan.target), 1)
    return Score(1, plan.ratio(value), float(plan.is_met_by(value)))


def summarise_day(habits: Iterable[HabitHistory], day: date) -> DaySummary:
    habits = list(habits)
    score = total(score_day(habit, day) for habit in habits)
    return DaySummary(
        day=day,
        scheduled=round(score.expected),
        completed=round(score.successes),
        completion_rate=score.completion_rate,
        minutes=sum(habit.minutes_on(day) for habit in habits),
    )
