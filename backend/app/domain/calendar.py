"""Date ranges. Weeks are ISO weeks, Monday to Sunday."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo

PeriodType = Literal["week", "month"]


@dataclass(frozen=True)
class DateRange:
    """Inclusive on both ends."""

    start: date
    end: date

    def __len__(self) -> int:
        return max(0, (self.end - self.start).days + 1)

    def __iter__(self) -> Iterator[date]:
        for offset in range(len(self)):
            yield self.start + timedelta(days=offset)

    def clip(self, start: date, end: date) -> "DateRange":
        return DateRange(max(self.start, start), min(self.end, end))


def today_in(tz_name: str, now: datetime | None = None) -> date:
    """The calendar date a user is living right now."""
    return (now or datetime.now(timezone.utc)).astimezone(ZoneInfo(tz_name)).date()


def week_of(day: date) -> DateRange:
    start = day - timedelta(days=day.weekday())
    return DateRange(start, start + timedelta(days=6))


def month_of(day: date) -> DateRange:
    start = day.replace(day=1)
    next_month = (start + timedelta(days=32)).replace(day=1)
    return DateRange(start, next_month - timedelta(days=1))


def period_of(period: PeriodType, day: date) -> DateRange:
    return week_of(day) if period == "week" else month_of(day)


def previous_period(period: PeriodType, current: DateRange) -> DateRange:
    return period_of(period, current.start - timedelta(days=1))


def preceding_range(current: DateRange) -> DateRange:
    """The range of equal length that ends the day before ``current`` starts."""
    return DateRange(
        current.start - timedelta(days=len(current)), current.start - timedelta(days=1)
    )
