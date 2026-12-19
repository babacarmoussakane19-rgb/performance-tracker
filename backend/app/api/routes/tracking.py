from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.schemas.tracking import HistoryEntry, TrackingDay
from app.services import tracking

router = APIRouter(prefix="/tracking", tags=["Tracking"])


@router.get("/history")
def list_history(
    user: CurrentUser,
    db: DbSession,
    habit_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[HistoryEntry]:
    return tracking.list_history(db, user, limit, offset, habit_id)


@router.get("/{day}")
def get_day(day: date, user: CurrentUser, db: DbSession) -> TrackingDay:
    return tracking.get_day(db, user, day)
