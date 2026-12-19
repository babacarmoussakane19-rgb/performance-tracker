"""SQLAlchemy models. Importing this package registers every table."""

from app.models.goal import Goal, Milestone
from app.models.habit import Habit, HabitCategory, HabitEntry, HabitSchedule
from app.models.report import Report
from app.models.user import User

__all__ = [
    "Goal",
    "Habit",
    "HabitCategory",
    "HabitEntry",
    "HabitSchedule",
    "Milestone",
    "Report",
    "User",
]
