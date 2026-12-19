"""Loads ORM rows into the domain's in-memory model."""

from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.goals import GoalSpec
from app.domain.history import HabitHistory, Plan
from app.models import Goal, Habit, HabitEntry, HabitSchedule, User


def load_histories(db: Session, user: User, habit_id: int | None = None) -> dict[int, HabitHistory]:
    """Every habit of the user with all its entries, in creation order.

    One query for habits, one for schedules, one for entries, whatever the volume.
    """
    query = select(Habit).where(Habit.user_id == user.id).order_by(Habit.id)
    if habit_id is not None:
        query = query.where(Habit.id == habit_id)
    habits = db.scalars(query).all()

    entries: dict[int, dict[date, float]] = defaultdict(dict)
    rows = db.execute(
        select(HabitEntry.habit_id, HabitEntry.entry_date, HabitEntry.value).where(
            HabitEntry.habit_id.in_([habit.id for habit in habits])
        )
    )
    for row in rows:
        entries[row.habit_id][row.entry_date] = float(row.value)
    return {habit.id: to_history(habit, entries[habit.id]) for habit in habits}


def to_history(habit: Habit, entries: dict[date, float]) -> HabitHistory:
    return HabitHistory(
        id=habit.id,
        name=habit.name,
        habit_type=habit.habit_type,
        unit=habit.unit,
        color=habit.color,
        icon=habit.icon,
        start_date=habit.start_date,
        is_active=habit.is_active,
        plans=tuple(to_plan(schedule) for schedule in habit.schedules),
        category_id=habit.category_id,
        category_name=habit.category.name if habit.category else None,
        category_color=habit.category.color if habit.category else None,
        entries=entries,
    )


def to_plan(schedule: HabitSchedule) -> Plan:
    return Plan(
        effective_from=schedule.effective_from,
        frequency=schedule.frequency,
        target=float(schedule.target_value),
        threshold=float(schedule.completion_threshold),
        weekdays=frozenset(schedule.weekdays or ()),
        times_per_week=schedule.times_per_week or 0,
        paused=schedule.is_paused,
    )


def to_goal_spec(goal: Goal) -> GoalSpec:
    return GoalSpec(
        goal_type=goal.goal_type,
        target_value=float(goal.target_value),
        target_periods=goal.target_periods,
        start_date=goal.start_date,
        deadline=goal.deadline,
    )
