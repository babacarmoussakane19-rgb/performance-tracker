from datetime import date, datetime, time
from typing import Annotated

from pydantic import Field, model_validator

from app.schemas.common import Cadence, Color, Frequency, HabitType, Name, Schema

Amount = Annotated[float, Field(gt=0, le=1_000_000, multiple_of=0.01)]


class CategoryWrite(Schema):
    name: Annotated[Name, Field(max_length=50)]
    color: Color = "slate"


class CategoryRead(Schema):
    id: int
    name: str
    color: Color


class ScheduleWrite(Schema):
    frequency: Frequency = "daily"
    weekdays: list[Annotated[int, Field(ge=0, le=6)]] | None = Field(
        default=None, description="0 = Monday ... 6 = Sunday. Only for 'weekdays'."
    )
    times_per_week: Annotated[int, Field(ge=1, le=7)] | None = None
    target_value: Amount = Field(
        default=1, description="Daily target, or the whole week's for 'weekly_total'."
    )
    completion_threshold: Annotated[float, Field(ge=0.1, le=1, multiple_of=0.01)] = Field(
        default=1, description="Share of the target from which a day counts as successful."
    )

    @model_validator(mode="after")
    def check_frequency(self) -> "ScheduleWrite":
        if self.frequency == "weekdays":
            if not self.weekdays:
                raise ValueError("Choose at least one weekday")
            self.weekdays = sorted(set(self.weekdays))
        else:
            self.weekdays = None
        if self.frequency == "times_per_week":
            if self.times_per_week is None:
                raise ValueError("times_per_week is required for this frequency")
        else:
            self.times_per_week = None
        return self


class HabitWrite(Schema):
    name: Annotated[Name, Field(max_length=100)]
    description: Annotated[str, Field(max_length=1000)] = ""
    category_id: int | None = None
    icon: Annotated[str, Field(pattern=r"^[a-z0-9-]{1,40}$")] = "target"
    color: Color = "blue"
    habit_type: HabitType
    unit: Annotated[str, Field(max_length=30)] = ""
    schedule: ScheduleWrite = ScheduleWrite()
    reminder_enabled: bool = False
    reminder_time: time | None = None

    @model_validator(mode="after")
    def check_type(self) -> "HabitWrite":
        schedule = self.schedule
        if self.habit_type == "boolean":
            self.unit = ""
            schedule.target_value = 1
            schedule.completion_threshold = 1
            if schedule.frequency == "weekly_total":
                raise ValueError("A yes/no habit cannot have a weekly total")
        if self.habit_type == "duration" and self.unit not in ("minutes", "hours"):
            raise ValueError("A duration is measured in 'minutes' or 'hours'")
        if self.habit_type == "rating":
            self.unit = "/10"
            if schedule.target_value > 10:
                raise ValueError("A rating target cannot exceed 10")
            if schedule.frequency == "weekly_total":
                raise ValueError("Ratings cannot be added up into a weekly total")
        if self.reminder_enabled and self.reminder_time is None:
            raise ValueError("Choose a time for the reminder")
        return self


class HabitCreate(HabitWrite):
    start_date: date | None = Field(default=None, description="Defaults to today.")


class ScheduleRead(Schema):
    frequency: Frequency
    weekdays: list[int] | None
    times_per_week: int | None
    target_value: float
    completion_threshold: float
    effective_from: date


class StreakRead(Schema):
    current: int
    longest: int
    cadence: Cadence
    successful_days: int
    missed: int


class HabitRead(Schema):
    id: int
    name: str
    description: str
    category: CategoryRead | None
    icon: str
    color: Color
    habit_type: HabitType
    unit: str
    schedule: ScheduleRead
    start_date: date
    is_active: bool
    archived_at: datetime | None
    reminder_enabled: bool
    reminder_time: time | None
    created_at: datetime
    has_entries: bool
    streak: StreakRead
    completion_rate: float | None = Field(description="Since the habit started, in percent.")


class EntryWrite(Schema):
    value: Annotated[float, Field(ge=0, le=1_000_000, multiple_of=0.01)]
    note: Annotated[str, Field(max_length=1000)] = ""


class EntryRead(Schema):
    id: int
    habit_id: int
    entry_date: date
    value: float
    note: str
    updated_at: datetime
