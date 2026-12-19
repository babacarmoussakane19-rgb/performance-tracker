from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lowercase"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    display_name: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(String(255))
    # IANA name. It decides which calendar date "today" is for this user.
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    # Embedded in every token; incrementing it revokes all existing sessions.
    token_version: Mapped[int] = mapped_column(default=0, server_default="0")
