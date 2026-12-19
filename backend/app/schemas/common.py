from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

HabitType = Literal["boolean", "quantitative", "duration", "count", "rating"]
Frequency = Literal["daily", "weekdays", "times_per_week", "weekly_total"]
PeriodType = Literal["week", "month"]
Cadence = Literal["day", "week"]
Color = Literal["blue", "aqua", "yellow", "green", "violet", "red", "magenta", "orange", "slate"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Period(Schema):
    start: date
    end: date
