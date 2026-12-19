import math

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, RuleViolationError
from app.domain.goals import evaluate_goal
from app.domain.history import HabitHistory
from app.models import Goal, Habit, Milestone, User
from app.schemas.goal import GoalCreate, GoalRead, GoalWrite, MilestoneRead, MilestoneWrite
from app.services.clock import today_for
from app.services.habits import get_owned_habit
from app.services.histories import load_histories, to_goal_spec
from app.services.reports import discard_reports_from


def get_owned_goal(db: Session, user: User, goal_id: int) -> Goal:
    goal = db.scalar(
        select(Goal).join(Goal.habit).where(Goal.id == goal_id, Habit.user_id == user.id)
    )
    if goal is None:
        raise NotFoundError("Goal not found.")
    return goal


def list_goals(db: Session, user: User) -> list[GoalRead]:
    histories = load_histories(db, user)
    goals = db.scalars(
        select(Goal).join(Goal.habit).where(Habit.user_id == user.id).order_by(Goal.id)
    )
    return [_to_read(goal, histories[goal.habit_id], user) for goal in goals]


def get_goal(db: Session, user: User, goal_id: int) -> GoalRead:
    goal = get_owned_goal(db, user, goal_id)
    return _to_read(goal, load_histories(db, user, goal.habit_id)[goal.habit_id], user)


def create_goal(db: Session, user: User, data: GoalCreate) -> GoalRead:
    habit = get_owned_habit(db, user, data.habit_id)
    if data.goal_type in ("total_value", "daily_value") and habit.habit_type in (
        "boolean",
        "rating",
    ):
        raise RuleViolationError("This goal needs a habit that records an amount.")
    goal = Goal(
        habit_id=habit.id,
        goal_type=data.goal_type,
        title=data.title,
        target_value=data.target_value,
        target_periods=data.target_periods,
        start_date=data.start_date or today_for(user),
        deadline=data.deadline,
    )
    _check_dates(goal, user)
    goal.milestones = _default_milestones(to_goal_spec(goal).required)
    db.add(goal)
    db.flush()
    discard_reports_from(db, user, goal.start_date)
    db.commit()
    return get_goal(db, user, goal.id)


def update_goal(db: Session, user: User, goal_id: int, data: GoalWrite) -> GoalRead:
    goal = get_owned_goal(db, user, goal_id)
    earliest = goal.start_date
    # Re-checks the cross-field rules against the goal's own, immutable type.
    try:
        GoalCreate.model_validate(
            {**data.model_dump(), "habit_id": goal.habit_id, "goal_type": goal.goal_type}
        )
    except ValidationError as exc:
        message = exc.errors()[0]["msg"].removeprefix("Value error, ")
        raise RuleViolationError(message) from exc
    old_required = to_goal_spec(goal).required
    goal.title = data.title
    goal.target_value = data.target_value  # type: ignore[assignment]
    if goal.target_periods is not None:
        goal.target_periods = data.target_periods
    goal.start_date = data.start_date or goal.start_date
    goal.deadline = data.deadline
    _check_dates(goal, user)
    required = to_goal_spec(goal).required
    if required != old_required:
        goal.milestones = []
        db.flush()
        goal.milestones = _default_milestones(required)
    discard_reports_from(db, user, min(earliest, goal.start_date))
    db.commit()
    return get_goal(db, user, goal.id)


def delete_goal(db: Session, user: User, goal_id: int) -> None:
    goal = get_owned_goal(db, user, goal_id)
    discard_reports_from(db, user, goal.start_date)
    db.delete(goal)
    db.commit()


def add_milestone(db: Session, user: User, goal_id: int, data: MilestoneWrite) -> GoalRead:
    goal = get_owned_goal(db, user, goal_id)
    if data.target_value > to_goal_spec(goal).required:
        raise RuleViolationError("A milestone cannot be beyond the goal itself.")
    db.add(Milestone(goal_id=goal.id, title=data.title, target_value=data.target_value))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("There is already a milestone at this value.") from exc
    db.refresh(goal, ["milestones"])
    return get_goal(db, user, goal_id)


def delete_milestone(db: Session, user: User, goal_id: int, milestone_id: int) -> GoalRead:
    goal = get_owned_goal(db, user, goal_id)
    milestone = next((m for m in goal.milestones if m.id == milestone_id), None)
    if milestone is None:
        raise NotFoundError("Milestone not found.")
    goal.milestones.remove(milestone)
    db.commit()
    return get_goal(db, user, goal_id)


def _check_dates(goal: Goal, user: User) -> None:
    if goal.start_date > today_for(user):
        raise RuleViolationError("A goal cannot start in the future.")
    if goal.deadline and goal.deadline < goal.start_date:
        raise RuleViolationError("The deadline must come after the start date.")


def _default_milestones(required: float) -> list[Milestone]:
    """Quarter marks, plus the goal itself. Short goals only get the finish line."""
    if required < 4:
        return [Milestone(title="Goal reached", target_value=required)]
    marks = [
        ("First quarter", math.ceil(required * 0.25)),
        ("Halfway", math.ceil(required * 0.5)),
        ("Final stretch", math.ceil(required * 0.75)),
        ("Goal reached", required),
    ]
    unique = {value: title for title, value in marks}
    return [Milestone(title=title, target_value=value) for value, title in unique.items()]


def _units(goal: Goal, cadence: str) -> tuple[str, str]:
    """(unit of the overall progress, unit of the current period's figure)."""
    unit = goal.habit.unit or "units"
    return {
        "total_sessions": ("sessions", ""),
        "total_value": (unit, ""),
        "streak": (f"{cadence}s in a row", f"{cadence}s in a row"),
        "weekly_sessions": ("weeks", "sessions"),
        "daily_value": ("days", unit),
    }[goal.goal_type]


def _to_read(goal: Goal, history: HabitHistory, user: User) -> GoalRead:
    progress = evaluate_goal(to_goal_spec(goal), history, today_for(user))
    cadence = history.plans[-1].cadence
    progress_unit, period_unit = _units(goal, cadence)
    return GoalRead(
        id=goal.id,
        habit_id=goal.habit_id,
        habit_name=history.name,
        habit_icon=history.icon,
        habit_color=history.color,  # type: ignore[arg-type]
        title=goal.title,
        goal_type=goal.goal_type,  # type: ignore[arg-type]
        target_value=float(goal.target_value),
        target_periods=goal.target_periods,
        start_date=goal.start_date,
        deadline=goal.deadline,
        progress_unit=progress_unit,
        period_unit=period_unit,
        cadence=cadence,
        value=progress.value,
        required=progress.required,
        percent=progress.percent,
        status=progress.status,
        achieved_on=progress.achieved_on,
        current_period_value=progress.current_period_value,
        projected_on=progress.projected_on,
        milestones=[
            MilestoneRead(
                id=milestone.id,
                title=milestone.title,
                target_value=float(milestone.target_value),
                reached_on=progress.reached_on(float(milestone.target_value)),
            )
            for milestone in goal.milestones
        ],
    )
