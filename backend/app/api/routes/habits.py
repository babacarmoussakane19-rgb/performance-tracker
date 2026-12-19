from datetime import date

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.habit import (
    CategoryRead,
    CategoryWrite,
    EntryRead,
    EntryWrite,
    HabitCreate,
    HabitRead,
    HabitWrite,
)
from app.services import habits, tracking

router = APIRouter(tags=["Habits"])


@router.get("/habits")
def list_habits(user: CurrentUser, db: DbSession) -> list[HabitRead]:
    return habits.list_habits(db, user)


@router.post("/habits", status_code=status.HTTP_201_CREATED)
def create_habit(data: HabitCreate, user: CurrentUser, db: DbSession) -> HabitRead:
    return habits.create_habit(db, user, data)


@router.get("/habits/{habit_id}")
def get_habit(habit_id: int, user: CurrentUser, db: DbSession) -> HabitRead:
    return habits.get_habit(db, user, habit_id)


@router.put("/habits/{habit_id}")
def update_habit(habit_id: int, data: HabitWrite, user: CurrentUser, db: DbSession) -> HabitRead:
    """Schedule and target changes apply from today and leave past results untouched."""
    return habits.update_habit(db, user, habit_id, data)


@router.post("/habits/{habit_id}/archive")
def archive_habit(habit_id: int, user: CurrentUser, db: DbSession) -> HabitRead:
    return habits.archive_habit(db, user, habit_id)


@router.post("/habits/{habit_id}/restore")
def restore_habit(habit_id: int, user: CurrentUser, db: DbSession) -> HabitRead:
    return habits.restore_habit(db, user, habit_id)


@router.delete("/habits/{habit_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_habit(habit_id: int, user: CurrentUser, db: DbSession) -> None:
    """Permanently removes the habit with its entries and goals."""
    habits.delete_habit(db, user, habit_id)


@router.put("/habits/{habit_id}/entries/{day}", tags=["Tracking"])
def save_entry(
    habit_id: int, day: date, data: EntryWrite, user: CurrentUser, db: DbSession
) -> EntryRead:
    """Create or replace the entry of that day. There is never more than one."""
    return EntryRead.model_validate(tracking.save_entry(db, user, habit_id, day, data))


@router.delete(
    "/habits/{habit_id}/entries/{day}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Tracking"],
)
def delete_entry(habit_id: int, day: date, user: CurrentUser, db: DbSession) -> None:
    tracking.delete_entry(db, user, habit_id, day)


@router.get("/categories")
def list_categories(user: CurrentUser, db: DbSession) -> list[CategoryRead]:
    return [CategoryRead.model_validate(c) for c in habits.list_categories(db, user)]


@router.post("/categories", status_code=status.HTTP_201_CREATED)
def create_category(data: CategoryWrite, user: CurrentUser, db: DbSession) -> CategoryRead:
    return CategoryRead.model_validate(habits.save_category(db, user, data))


@router.put("/categories/{category_id}")
def update_category(
    category_id: int, data: CategoryWrite, user: CurrentUser, db: DbSession
) -> CategoryRead:
    return CategoryRead.model_validate(habits.save_category(db, user, data, category_id))


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: int, user: CurrentUser, db: DbSession) -> None:
    """Keeps the habits it contains, which become uncategorised."""
    habits.delete_category(db, user, category_id)
