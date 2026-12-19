"""Daily tracking: reading a day, recording and clearing entries."""

from collections import defaultdict
from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, RuleViolationError
from app.domain.calendar import week_of
from app.domain.history import HabitHistory, Plan
from app.domain.scoring import Score, score_day, summarise_day, total
from app.domain.streaks import summarise_streaks
from app.models import Habit, HabitEntry, User
from app.schemas.habit import EntryRead, EntryWrite, StreakRead
from app.schemas.tracking import (
    CategoryDay,
    DaySummaryRead,
    HistoryEntry,
    TrackingDay,
    TrackingItem,
    WeekProgress,
)
from app.services.clock import today_for
from app.services.habits import get_owned_habit
from app.services.histories import load_histories
from app.services.reports import discard_reports_from


def get_day(db: Session, user: User, day: date) -> TrackingDay:
    today = today_for(user)
    if day > today:
        raise RuleViolationError("This day has not started yet.")
    histories = load_histories(db, user)
    entries = {
        entry.habit_id: entry
        for entry in db.scalars(
            select(HabitEntry)
            .join(Habit)
            .where(Habit.user_id == user.id, HabitEntry.entry_date == day)
        )
    }
    items = []
    for habit in histories.values():
        plan = habit.plan_on(day)
        entry = entries.get(habit.id)
        # An entry on an unscheduled day still shows, so it can be reviewed or removed.
        if plan and (plan.is_due_on(day) or plan.is_flexible or entry):
            items.append(_to_item(habit, plan, entry, day, today))

    return TrackingDay(
        day=day,
        today=today,
        summary=DaySummaryRead.model_validate(summarise_day(histories.values(), day)),
        categories=_by_category(list(histories.values()), day),
        items=items,
    )


def save_entry(db: Session, user: User, habit_id: int, day: date, data: EntryWrite) -> HabitEntry:
    """Create or replace the single entry of a habit for a day.

    ``ON CONFLICT`` makes this atomic: two simultaneous saves cannot create duplicates.
    """
    habit = get_owned_habit(db, user, habit_id)
    if day > today_for(user):
        raise RuleViolationError("A future day cannot be recorded.")
    if day < habit.start_date:
        raise RuleViolationError(f"This habit started on {habit.start_date.isoformat()}.")
    if habit.habit_type == "boolean" and data.value not in (0, 1):
        raise RuleViolationError("A yes/no habit only accepts 0 or 1.")
    if habit.habit_type == "rating" and data.value > 10:
        raise RuleViolationError("A rating goes from 0 to 10.")
    if habit.habit_type == "duration" and data.value > (24 if habit.unit == "hours" else 1440):
        raise RuleViolationError("A day has only 24 hours.")
    if load_histories(db, user, habit_id)[habit_id].plan_on(day) is None:
        raise RuleViolationError("This habit was archived on that day.")

    values = {"value": data.value, "note": data.note.strip()}
    entry = db.scalars(
        insert(HabitEntry)
        .values(habit_id=habit_id, entry_date=day, **values)
        .on_conflict_do_update(
            index_elements=["habit_id", "entry_date"],
            set_={**values, "updated_at": func.now()},
        )
        .returning(HabitEntry),
        execution_options={"populate_existing": True},
    ).one()
    discard_reports_from(db, user, day)
    db.commit()
    return entry


def delete_entry(db: Session, user: User, habit_id: int, day: date) -> None:
    get_owned_habit(db, user, habit_id)
    result = db.execute(
        delete(HabitEntry).where(HabitEntry.habit_id == habit_id, HabitEntry.entry_date == day)
    )
    if result.rowcount == 0:
        raise NotFoundError("Nothing was recorded on that day.")
    discard_reports_from(db, user, day)
    db.commit()


def list_history(
    db: Session,
    user: User,
    limit: int,
    offset: int = 0,
    habit_id: int | None = None,
    histories: dict[int, HabitHistory] | None = None,
) -> list[HistoryEntry]:
    """Entries from the most recent day backwards."""
    query = (
        select(HabitEntry)
        .join(Habit)
        .where(Habit.user_id == user.id)
        .order_by(HabitEntry.entry_date.desc(), HabitEntry.updated_at.desc(), HabitEntry.id)
        .limit(limit)
        .offset(offset)
    )
    if habit_id is not None:
        query = query.where(HabitEntry.habit_id == habit_id)
    histories = histories or load_histories(db, user)
    result = []
    for entry in db.scalars(query):
        habit = histories[entry.habit_id]
        result.append(
            HistoryEntry(
                habit_id=habit.id,
                habit_name=habit.name,
                icon=habit.icon,
                color=habit.color,  # type: ignore[arg-type]
                habit_type=habit.habit_type,  # type: ignore[arg-type]
                unit=habit.unit,
                entry_date=entry.entry_date,
                value=float(entry.value),
                note=entry.note,
                is_successful=habit.is_successful_day(entry.entry_date),
                updated_at=entry.updated_at,
            )
        )
    return result


def _to_item(
    habit: HabitHistory, plan: Plan, entry: HabitEntry | None, day: date, today: date
) -> TrackingItem:
    value = habit.value_on(day)
    week = None
    if plan.is_flexible:
        days = week_of(day).clip(habit.start_date, today)
        if plan.frequency == "weekly_total":
            week = WeekProgress(done=sum(map(habit.value_on, days)), target=plan.target)
        else:
            done = sum(habit.is_successful_day(d) for d in days)
            week = WeekProgress(done=done, target=plan.times_per_week)
    return TrackingItem(
        habit_id=habit.id,
        name=habit.name,
        icon=habit.icon,
        color=habit.color,  # type: ignore[arg-type]
        category_name=habit.category_name,
        habit_type=habit.habit_type,  # type: ignore[arg-type]
        unit=habit.unit,
        frequency=plan.frequency,  # type: ignore[arg-type]
        target_value=plan.target,
        completion_threshold=plan.threshold,
        is_due=plan.is_due_on(day),
        entry=EntryRead.model_validate(entry) if entry else None,
        completion_rate=round(100 * plan.ratio(value), 1),
        is_successful=habit.is_successful_day(day),
        week=week,
        streak=StreakRead.model_validate(summarise_streaks(habit, today)),
    )


def _by_category(habits: list[HabitHistory], day: date) -> list[CategoryDay]:
    groups: dict[tuple[str, str], list[Score]] = defaultdict(list)
    for habit in habits:
        key = (habit.category_name or "Uncategorised", habit.category_color or "slate")
        groups[key].append(score_day(habit, day))
    result = []
    for (name, color), scores in groups.items():
        score = total(scores)
        if score.expected:
            result.append(
                CategoryDay(
                    name=name,
                    color=color,  # type: ignore[arg-type]
                    scheduled=round(score.expected),
                    completed=round(score.successes),
                    completion_rate=score.completion_rate,
                )
            )
    return result
