from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class HabitCategory(TimestampMixin, Base):
    __tablename__ = "habit_categories"
    __table_args__ = (UniqueConstraint("user_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(50))
    color: Mapped[str] = mapped_column(String(20))


class Habit(TimestampMixin, Base):
    __tablename__ = "habits"
    __table_args__ = (
        CheckConstraint(
            "habit_type IN ('boolean', 'quantitative', 'duration', 'count', 'rating')",
            name="habit_type",
        ),
        Index(None, "user_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("habit_categories.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    icon: Mapped[str] = mapped_column(String(40))
    color: Mapped[str] = mapped_column(String(20))
    habit_type: Mapped[str] = mapped_column(String(20))
    unit: Mapped[str] = mapped_column(String(30), default="", server_default="")
    start_date: Mapped[date]
    is_active: Mapped[bool] = mapped_column(default=True, server_default="true")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reminder_enabled: Mapped[bool] = mapped_column(default=False, server_default="false")
    reminder_time: Mapped[time | None]

    category: Mapped[HabitCategory | None] = relationship(lazy="joined")
    schedules: Mapped[list["HabitSchedule"]] = relationship(
        back_populates="habit",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="HabitSchedule.effective_from",
        lazy="selectin",
    )


class HabitSchedule(TimestampMixin, Base):
    """One version of a habit's plan, in force from ``effective_from`` onwards.

    Frequency, target and completion threshold are versioned together so that
    editing a habit never rewrites how past days were scored.
    """

    __tablename__ = "habit_schedules"
    __table_args__ = (
        UniqueConstraint("habit_id", "effective_from"),
        CheckConstraint(
            "frequency IN ('daily', 'weekdays', 'times_per_week', 'weekly_total')",
            name="frequency",
        ),
        CheckConstraint(
            "(frequency = 'weekdays') = (weekdays IS NOT NULL)", name="weekdays_presence"
        ),
        CheckConstraint(
            "weekdays IS NULL OR (cardinality(weekdays) BETWEEN 1 AND 7 "
            "AND weekdays <@ ARRAY[0,1,2,3,4,5,6]::smallint[])",
            name="weekdays_values",
        ),
        CheckConstraint(
            "(frequency = 'times_per_week') = (times_per_week IS NOT NULL)",
            name="times_per_week_presence",
        ),
        CheckConstraint("times_per_week BETWEEN 1 AND 7", name="times_per_week_range"),
        CheckConstraint("target_value > 0", name="target_positive"),
        CheckConstraint(
            "completion_threshold > 0 AND completion_threshold <= 1", name="threshold_range"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    habit_id: Mapped[int] = mapped_column(ForeignKey("habits.id", ondelete="CASCADE"))
    effective_from: Mapped[date]
    frequency: Mapped[str] = mapped_column(String(20))
    # 0 = Monday ... 6 = Sunday, as in date.weekday().
    weekdays: Mapped[list[int] | None] = mapped_column(ARRAY(SmallInteger))
    times_per_week: Mapped[int | None] = mapped_column(SmallInteger)
    # Set while the habit is archived: the plan is remembered but expects nothing.
    is_paused: Mapped[bool] = mapped_column(default=False, server_default="false")
    # Per day, except for 'weekly_total' where it covers the whole week.
    target_value: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    completion_threshold: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("1"))

    habit: Mapped[Habit] = relationship(back_populates="schedules")


class HabitEntry(TimestampMixin, Base):
    """What was recorded for one habit on one calendar date."""

    __tablename__ = "habit_entries"
    __table_args__ = (
        # Its index also serves every "entries of a habit between two dates" query.
        UniqueConstraint("habit_id", "entry_date"),
        CheckConstraint("value >= 0", name="value_not_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    habit_id: Mapped[int] = mapped_column(ForeignKey("habits.id", ondelete="CASCADE"))
    entry_date: Mapped[date]
    value: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    note: Mapped[str] = mapped_column(Text, default="", server_default="")
