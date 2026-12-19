from datetime import date
from typing import Literal

from pydantic import Field

from app.schemas.common import Cadence, Color, HabitType, Period, PeriodType, Schema
from app.schemas.habit import StreakRead
from app.schemas.tracking import DaySummaryRead, HistoryEntry

TrendName = Literal["improving", "declining", "stable"]


class ScoreRead(Schema):
    """Rates are percentages; null means nothing was scheduled, which is not 0%."""

    expected: float
    successes: float
    completion_rate: float | None
    consistency: float | None
    performance: float | None


class HabitScoreRead(Schema):
    habit_id: int
    name: str
    icon: str
    color: Color
    score: ScoreRead
    minutes: float
    streak: StreakRead


class CategoryScoreRead(Schema):
    name: str
    color: Color
    score: ScoreRead
    minutes: float


class WeekScoreRead(Schema):
    period: Period
    score: ScoreRead
    minutes: float


class ComparisonRead(Schema):
    available: bool
    reason: str
    previous: Period | None
    previous_score: ScoreRead
    previous_minutes: float
    completion_delta: float | None
    performance_delta: float | None
    minutes_delta: float | None


class OverviewRead(Schema):
    period: Period
    score: ScoreRead
    minutes: float
    entries: int
    days: list[DaySummaryRead]
    weeks: list[WeekScoreRead]
    categories: list[CategoryScoreRead]
    habits: list[HabitScoreRead]
    trend: TrendName | None
    comparison: ComparisonRead


class InsightRead(Schema):
    kind: Literal["consistency", "habit", "streak", "target", "rhythm", "association"]
    tone: Literal["positive", "attention", "neutral"]
    title: str
    detail: str
    habit_id: int | None


class ActivityStreak(Schema):
    current: int
    longest: int


class DashboardRead(Schema):
    today: DaySummaryRead
    active_habits: int
    total_entries: int
    consistency: ScoreRead = Field(description="Last 30 days.")
    week: OverviewRead = Field(description="The ISO week in progress.")
    last_30_days: OverviewRead
    activity_streak: ActivityStreak
    heatmap: list[DaySummaryRead] = Field(description="Last 26 weeks, starting on a Monday.")
    recent: list[HistoryEntry]
    insights: list[InsightRead]


class HabitDay(Schema):
    day: date
    value: float | None
    target: float | None = Field(description="Null on days without a daily target.")
    is_due: bool
    is_successful: bool


class HabitAnalytics(Schema):
    habit_id: int
    name: str
    icon: str
    color: Color
    habit_type: HabitType
    unit: str
    cadence: Cadence
    period: Period
    score: ScoreRead
    streak: StreakRead
    average: float | None = Field(description="Mean over the days with an entry.")
    maximum: float | None
    total: float
    logged_days: int
    minutes: float
    days: list[HabitDay]
    weeks: list[WeekScoreRead]
    comparison: ComparisonRead


class GoalSnapshot(Schema):
    title: str
    habit_name: str
    percent: float
    status: Literal["active", "achieved", "overdue"]


class PeriodPoint(Schema):
    period: Period
    performance: float | None
    completion_rate: float | None


class ReportPayload(Schema):
    overview: OverviewRead
    best_habits: list[HabitScoreRead]
    needs_attention: list[HabitScoreRead]
    highlights: list[str]
    goals: list[GoalSnapshot]
    evolution: list[PeriodPoint] = Field(description="Up to six periods, oldest first.")


class ReportSummary(Schema):
    id: int
    period_type: PeriodType
    period: Period
    performance: float | None
    completion_rate: float | None
    performance_delta: float | None
    minutes: float


class ReportRead(Schema):
    id: int | None = Field(description="Null for the preview of the period in progress.")
    period_type: PeriodType
    period: Period
    in_progress: bool
    payload: ReportPayload
