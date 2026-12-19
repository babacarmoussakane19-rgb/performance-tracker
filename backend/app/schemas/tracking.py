from datetime import date, datetime

from pydantic import Field

from app.schemas.common import Color, Frequency, HabitType, Schema
from app.schemas.habit import EntryRead, StreakRead


class WeekProgress(Schema):
    """Progress of a flexible habit within the selected day's week."""

    done: float
    target: float


class TrackingItem(Schema):
    habit_id: int
    name: str
    icon: str
    color: Color
    category_name: str | None
    habit_type: HabitType
    unit: str
    frequency: Frequency
    target_value: float
    completion_threshold: float
    is_due: bool = Field(description="False for flexible habits, which have no fixed day.")
    entry: EntryRead | None
    completion_rate: float
    is_successful: bool
    week: WeekProgress | None
    streak: StreakRead


class DaySummaryRead(Schema):
    day: date
    scheduled: int
    completed: int
    completion_rate: float | None
    minutes: float


class CategoryDay(Schema):
    name: str
    color: Color
    scheduled: int
    completed: int
    completion_rate: float | None


class TrackingDay(Schema):
    day: date
    today: date
    summary: DaySummaryRead
    categories: list[CategoryDay]
    items: list[TrackingItem]


class HistoryEntry(Schema):
    habit_id: int
    habit_name: str
    icon: str
    color: Color
    habit_type: HabitType
    unit: str
    entry_date: date
    value: float
    note: str
    is_successful: bool
    updated_at: datetime
