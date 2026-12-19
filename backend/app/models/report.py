from datetime import date
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin


class Report(TimestampMixin, Base):
    """Snapshot of a finished week or month.

    The payload is a document rendered as a whole, hence JSONB. Any change to the
    underlying history deletes the affected snapshots, which are then rebuilt.
    """

    __tablename__ = "reports"
    __table_args__ = (
        UniqueConstraint("user_id", "period_type", "period_start"),
        CheckConstraint("period_type IN ('week', 'month')", name="period_type"),
        CheckConstraint("period_end > period_start", name="period_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    period_type: Mapped[str] = mapped_column(String(10))
    period_start: Mapped[date]
    period_end: Mapped[date]
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
