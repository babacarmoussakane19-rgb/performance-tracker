"""Habit and category management."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, RuleViolationError
from app.domain.calendar import DateRange
from app.domain.history import HabitHistory
from app.domain.scoring import score_habit
from app.domain.streaks import summarise_streaks
from app.models import Habit, HabitCategory, HabitEntry, HabitSchedule, User
from app.schemas.habit import (
    CategoryRead,
    CategoryWrite,
    HabitCreate,
    HabitRead,
    HabitWrite,
    ScheduleRead,
    ScheduleWrite,
    StreakRead,
)
from app.services.clock import today_for
from app.services.histories import load_histories
from app.services.reports import discard_reports_from


def get_owned_habit(db: Session, user: User, habit_id: int) -> Habit:
    habit = db.scalar(select(Habit).where(Habit.id == habit_id, Habit.user_id == user.id))
    if habit is None:
        raise NotFoundError("Habit not found.")
    return habit


def list_habits(db: Session, user: User) -> list[HabitRead]:
    histories = load_histories(db, user)
    habits = db.scalars(
        select(Habit).where(Habit.user_id == user.id).order_by(Habit.is_active.desc(), Habit.id)
    )
    today = today_for(user)
    return [_to_read(habit, histories[habit.id], today) for habit in habits]


def get_habit(db: Session, user: User, habit_id: int) -> HabitRead:
    habit = get_owned_habit(db, user, habit_id)
    return _to_read(habit, load_histories(db, user, habit_id)[habit_id], today_for(user))


def create_habit(db: Session, user: User, data: HabitCreate) -> HabitRead:
    today = today_for(user)
    start_date = data.start_date or today
    if start_date > today:
        raise RuleViolationError("A habit cannot start in the future.")
    _check_category(db, user, data.category_id)

    habit = Habit(
        user_id=user.id,
        start_date=start_date,
        **data.model_dump(exclude={"schedule", "start_date"}),
    )
    habit.schedules = [_new_schedule(data.schedule, start_date)]
    db.add(habit)
    db.flush()
    discard_reports_from(db, user, start_date)
    db.commit()
    return get_habit(db, user, habit.id)


def update_habit(db: Session, user: User, habit_id: int, data: HabitWrite) -> HabitRead:
    """Plan changes apply from today; earlier days keep the plan they were done under."""
    habit = get_owned_habit(db, user, habit_id)
    _check_category(db, user, data.category_id)
    if _has_entries(db, habit.id):
        if data.habit_type != habit.habit_type:
            raise ConflictError("The type cannot change once a habit has entries.")
        if habit.habit_type == "duration" and data.unit != habit.unit:
            raise ConflictError("Minutes and hours cannot be swapped once a habit has entries.")

    for field, value in data.model_dump(exclude={"schedule"}).items():
        setattr(habit, field, value)
    _change_plan(db, habit, data.schedule, today_for(user))
    # Snapshots carry the habit's name, colour and category.
    discard_reports_from(db, user, habit.start_date)
    db.commit()
    db.expire(habit, ["category"])  # still points at the previous one
    return get_habit(db, user, habit.id)


def archive_habit(db: Session, user: User, habit_id: int) -> HabitRead:
    """Pause the plan. Past results stay; the days ahead expect nothing."""
    habit = get_owned_habit(db, user, habit_id)
    if habit.is_active:
        today = today_for(user)
        logged_today = db.scalar(
            select(exists().where(HabitEntry.habit_id == habit.id, HabitEntry.entry_date == today))
        )
        pause_from = today + timedelta(days=1) if logged_today else today
        paused = _copy_schedule(habit.schedules[-1], pause_from, is_paused=True)
        _put_schedule(db, habit, paused)
        habit.is_active = False
        habit.archived_at = datetime.now(timezone.utc)
        db.commit()
    return get_habit(db, user, habit.id)


def restore_habit(db: Session, user: User, habit_id: int) -> HabitRead:
    habit = get_owned_habit(db, user, habit_id)
    if not habit.is_active:
        _put_schedule(db, habit, _copy_schedule(habit.schedules[-1], today_for(user)))
        habit.is_active = True
        habit.archived_at = None
        db.commit()
    return get_habit(db, user, habit.id)


def delete_habit(db: Session, user: User, habit_id: int) -> None:
    habit = get_owned_habit(db, user, habit_id)
    discard_reports_from(db, user, habit.start_date)
    db.delete(habit)
    db.commit()


# Plan versions -------------------------------------------------------------------


def _new_schedule(data: ScheduleWrite, effective_from: date) -> HabitSchedule:
    return HabitSchedule(
        effective_from=effective_from,
        frequency=data.frequency,
        weekdays=data.weekdays,
        times_per_week=data.times_per_week,
        is_paused=False,
        target_value=Decimal(str(data.target_value)),
        completion_threshold=Decimal(str(data.completion_threshold)),
    )


def _copy_schedule(
    source: HabitSchedule, effective_from: date, is_paused: bool = False
) -> HabitSchedule:
    return HabitSchedule(
        effective_from=effective_from,
        frequency=source.frequency,
        weekdays=source.weekdays,
        times_per_week=source.times_per_week,
        is_paused=is_paused,
        target_value=source.target_value,
        completion_threshold=source.completion_threshold,
    )


def _change_plan(db: Session, habit: Habit, data: ScheduleWrite, today: date) -> None:
    current = habit.schedules[-1]
    # An archived habit stays paused: its new plan starts counting once restored.
    new = _new_schedule(data, max(today, current.effective_from))
    new.is_paused = current.is_paused
    if not _same_plan(new, current):
        _put_schedule(db, habit, new)


def _same_plan(a: HabitSchedule, b: HabitSchedule) -> bool:
    fields = (
        "frequency",
        "weekdays",
        "times_per_week",
        "target_value",
        "completion_threshold",
    )
    return all(getattr(a, field) == getattr(b, field) for field in fields)


def _put_schedule(db: Session, habit: Habit, new: HabitSchedule) -> None:
    """Make ``new`` the last version, replacing any that starts on or after it."""
    habit.schedules = [s for s in habit.schedules if s.effective_from < new.effective_from]
    db.flush()  # removes the replaced versions before the unique constraint is checked
    habit.schedules.append(new)
    db.flush()


# Helpers -------------------------------------------------------------------------


def _has_entries(db: Session, habit_id: int) -> bool:
    return bool(db.scalar(select(exists().where(HabitEntry.habit_id == habit_id))))


def _to_read(habit: Habit, history: HabitHistory, today: date) -> HabitRead:
    lifetime = score_habit(history, DateRange(habit.start_date, today), today)
    return HabitRead(
        id=habit.id,
        name=habit.name,
        description=habit.description,
        category=CategoryRead.model_validate(habit.category) if habit.category else None,
        icon=habit.icon,
        color=habit.color,  # type: ignore[arg-type]
        habit_type=habit.habit_type,  # type: ignore[arg-type]
        unit=habit.unit,
        schedule=ScheduleRead.model_validate(habit.schedules[-1]),
        start_date=habit.start_date,
        is_active=habit.is_active,
        archived_at=habit.archived_at,
        reminder_enabled=habit.reminder_enabled,
        reminder_time=habit.reminder_time,
        created_at=habit.created_at,
        has_entries=bool(history.entries),
        streak=StreakRead.model_validate(summarise_streaks(history, today)),
        completion_rate=lifetime.completion_rate,
    )


# Categories ----------------------------------------------------------------------


def _check_category(db: Session, user: User, category_id: int | None) -> None:
    if category_id is not None:
        get_owned_category(db, user, category_id)


def get_owned_category(db: Session, user: User, category_id: int) -> HabitCategory:
    category = db.scalar(
        select(HabitCategory).where(
            HabitCategory.id == category_id, HabitCategory.user_id == user.id
        )
    )
    if category is None:
        raise NotFoundError("Category not found.")
    return category


def list_categories(db: Session, user: User) -> list[HabitCategory]:
    return list(
        db.scalars(
            select(HabitCategory)
            .where(HabitCategory.user_id == user.id)
            .order_by(HabitCategory.name)
        )
    )


def save_category(
    db: Session, user: User, data: CategoryWrite, category_id: int | None = None
) -> HabitCategory:
    discard_reports_from(db, user, date.min)
    if category_id is None:
        category = HabitCategory(user_id=user.id)
        db.add(category)
    else:
        category = get_owned_category(db, user, category_id)
    category.name = data.name
    category.color = data.color
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("A category with this name already exists.") from exc
    return category


def delete_category(db: Session, user: User, category_id: int) -> None:
    """Its habits are kept and become uncategorised."""
    db.delete(get_owned_category(db, user, category_id))
    discard_reports_from(db, user, date.min)
    db.commit()
