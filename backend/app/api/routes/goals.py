from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.goal import GoalCreate, GoalRead, GoalWrite, MilestoneWrite
from app.services import goals

router = APIRouter(prefix="/goals", tags=["Goals"])


@router.get("")
def list_goals(user: CurrentUser, db: DbSession) -> list[GoalRead]:
    return goals.list_goals(db, user)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_goal(data: GoalCreate, user: CurrentUser, db: DbSession) -> GoalRead:
    return goals.create_goal(db, user, data)


@router.get("/{goal_id}")
def get_goal(goal_id: int, user: CurrentUser, db: DbSession) -> GoalRead:
    return goals.get_goal(db, user, goal_id)


@router.put("/{goal_id}")
def update_goal(goal_id: int, data: GoalWrite, user: CurrentUser, db: DbSession) -> GoalRead:
    """Changing the size of the goal resets its milestones."""
    return goals.update_goal(db, user, goal_id, data)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(goal_id: int, user: CurrentUser, db: DbSession) -> None:
    goals.delete_goal(db, user, goal_id)


@router.post("/{goal_id}/milestones", status_code=status.HTTP_201_CREATED)
def add_milestone(goal_id: int, data: MilestoneWrite, user: CurrentUser, db: DbSession) -> GoalRead:
    return goals.add_milestone(db, user, goal_id, data)


@router.delete("/{goal_id}/milestones/{milestone_id}")
def delete_milestone(goal_id: int, milestone_id: int, user: CurrentUser, db: DbSession) -> GoalRead:
    return goals.delete_milestone(db, user, goal_id, milestone_id)
