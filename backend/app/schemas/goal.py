from datetime import date
from typing import Annotated, Literal

from pydantic import Field, model_validator

from app.schemas.common import Cadence, Color, Name, Schema
from app.schemas.habit import Amount

GoalType = Literal["total_sessions", "total_value", "streak", "weekly_sessions", "daily_value"]


class GoalWrite(Schema):
    title: Annotated[Name, Field(max_length=120)]
    target_value: Amount
    target_periods: Annotated[int, Field(ge=1, le=3650)] | None = Field(
        default=None,
        description="Weeks (weekly_sessions) or days (daily_value) that must reach the target.",
    )
    start_date: date | None = Field(default=None, description="Defaults to today.")
    deadline: date | None = None


class GoalCreate(GoalWrite):
    habit_id: int
    goal_type: GoalType

    @model_validator(mode="after")
    def check_periods(self) -> "GoalCreate":
        if self.goal_type in ("weekly_sessions", "daily_value"):
            if self.target_periods is None:
                raise ValueError("Say for how many weeks or days the target must be met")
        else:
            self.target_periods = None
        if self.goal_type == "weekly_sessions" and self.target_value > 7:
            raise ValueError("A week has at most 7 daily sessions")
        counts_whole_units = self.goal_type in ("total_sessions", "streak", "weekly_sessions")
        if counts_whole_units and self.target_value != int(self.target_value):
            raise ValueError("This target must be a whole number")
        return self


class MilestoneWrite(Schema):
    title: Annotated[Name, Field(max_length=120)]
    target_value: Amount


class MilestoneRead(Schema):
    id: int
    title: str
    target_value: float
    reached_on: date | None


class GoalRead(Schema):
    id: int
    habit_id: int
    habit_name: str
    habit_icon: str
    habit_color: Color
    title: str
    goal_type: GoalType
    target_value: float
    target_periods: int | None
    start_date: date
    deadline: date | None
    progress_unit: str
    period_unit: str
    cadence: Cadence
    value: float
    required: float
    percent: float
    status: Literal["active", "achieved", "overdue"]
    achieved_on: date | None
    current_period_value: float | None
    projected_on: date | None
    milestones: list[MilestoneRead]
