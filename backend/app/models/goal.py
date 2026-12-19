from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin
from app.models.habit import Habit


class Goal(TimestampMixin, Base):
    """A target on one habit. Progress is always derived from entries, never stored."""

    __tablename__ = "goals"
    __table_args__ = (
        CheckConstraint(
            "goal_type IN ('total_sessions', 'total_value', 'streak', "
            "'weekly_sessions', 'daily_value')",
            name="goal_type",
        ),
        CheckConstraint("target_value > 0", name="target_positive"),
        CheckConstraint(
            "(goal_type IN ('weekly_sessions', 'daily_value')) = (target_periods IS NOT NULL)",
            name="target_periods_presence",
        ),
        CheckConstraint("target_periods > 0", name="target_periods_positive"),
        CheckConstraint("deadline >= start_date", name="deadline_after_start"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Ownership goes through the habit, so a goal can never belong to someone else.
    habit_id: Mapped[int] = mapped_column(ForeignKey("habits.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    goal_type: Mapped[str] = mapped_column(String(20))
    target_value: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    # For recurring goals: how many weeks or days must meet target_value.
    target_periods: Mapped[int | None]
    start_date: Mapped[date]
    deadline: Mapped[date | None]

    habit: Mapped[Habit] = relationship(lazy="joined")
    milestones: Mapped[list["Milestone"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Milestone.target_value",
        lazy="selectin",
    )


class Milestone(TimestampMixin, Base):
    __tablename__ = "milestones"
    __table_args__ = (
        UniqueConstraint("goal_id", "target_value"),
        CheckConstraint("target_value > 0", name="target_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(120))
    # Same scale as the goal's progress (sessions, units, streak length or periods).
    target_value: Mapped[Decimal] = mapped_column(Numeric(12, 2))
