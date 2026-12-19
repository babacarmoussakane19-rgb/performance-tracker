"""In-memory view of a habit, its versioned plans and its entries."""

from dataclasses import dataclass, field
from datetime import date
from typing import Literal

Cadence = Literal["day", "week"]

FIXED = frozenset({"daily", "weekdays"})
FLEXIBLE = frozenset({"times_per_week", "weekly_total"})

EPSILON = 1e-9


@dataclass(frozen=True)
class Plan:
    """What a habit asks for, from ``effective_from`` until the next plan."""

    effective_from: date
    frequency: str
    target: float = 1.0
    threshold: float = 1.0
    weekdays: frozenset[int] = frozenset()
    times_per_week: int = 0
    paused: bool = False

    @property
    def is_fixed(self) -> bool:
        return self.frequency in FIXED

    @property
    def is_flexible(self) -> bool:
        return self.frequency in FLEXIBLE

    @property
    def cadence(self) -> Cadence:
        return "week" if self.is_flexible else "day"

    def is_due_on(self, day: date) -> bool:
        """True when this exact day is compulsory. Flexible plans have no such day."""
        return self.frequency == "daily" or (
            self.frequency == "weekdays" and day.weekday() in self.weekdays
        )

    def ratio(self, value: float) -> float:
        """Share of the target reached, capped at 1: exceeding it earns no extra credit."""
        return min(1.0, value / self.target)

    def is_met_by(self, value: float) -> bool:
        return value > 0 and value / self.target + EPSILON >= self.threshold


@dataclass(frozen=True)
class HabitHistory:
    id: int
    name: str
    habit_type: str
    unit: str
    color: str
    icon: str
    start_date: date
    is_active: bool
    plans: tuple[Plan, ...]
    category_id: int | None = None
    category_name: str | None = None
    category_color: str | None = None
    entries: dict[date, float] = field(default_factory=dict)

    def plan_on(self, day: date) -> Plan | None:
        """The plan in force, or None before the habit started and while paused."""
        if day < self.start_date:
            return None
        current: Plan | None = None
        for plan in self.plans:
            if plan.effective_from > day:
                break
            current = plan
        return None if current is None or current.paused else current

    def value_on(self, day: date) -> float:
        return self.entries.get(day, 0.0)

    def is_successful_day(self, day: date) -> bool:
        """Did this day reach its target?

        Under a weekly total there is no daily target, so any progress counts.
        """
        value = self.value_on(day)
        plan = self.plan_on(day)
        if plan is None or value <= 0:
            return False
        return True if plan.frequency == "weekly_total" else plan.is_met_by(value)

    def minutes_on(self, day: date) -> float:
        if self.habit_type != "duration":
            return 0.0
        return self.value_on(day) * (60 if self.unit == "hours" else 1)
