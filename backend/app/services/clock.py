"""The only place that reads the current time for business purposes."""

from datetime import date

from app.domain.calendar import today_in
from app.models import User


def today_for(user: User) -> date:
    return today_in(user.timezone)
