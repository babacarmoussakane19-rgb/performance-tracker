from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AuthenticationError, ConflictError, RuleViolationError
from app.core.security import hash_password, login_throttle, verify_password
from app.models import HabitCategory, User
from app.schemas.user import PasswordChange, RegisterRequest, UserUpdate

DEFAULT_CATEGORIES = [
    ("Health", "green"),
    ("Learning", "blue"),
    ("Work", "violet"),
    ("Mind", "aqua"),
    ("Home", "yellow"),
]


def register(db: Session, data: RegisterRequest) -> User:
    user = User(
        email=data.email,
        display_name=data.display_name,
        password_hash=hash_password(data.password),
        timezone=data.timezone,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("An account already exists with this email.") from exc
    db.add_all(
        HabitCategory(user_id=user.id, name=name, color=color) for name, color in DEFAULT_CATEGORIES
    )
    db.commit()
    return user


def authenticate(db: Session, email: str, password: str, client: str) -> User:
    key = f"{client}|{email.lower()}"
    login_throttle.check(key)
    user = db.scalar(select(User).where(User.email == email.lower()))
    if not verify_password(password, user.password_hash if user else None):
        login_throttle.record_failure(key)
        raise AuthenticationError("Incorrect email or password.")
    assert user is not None
    login_throttle.clear(key)
    return user


def update_profile(db: Session, user: User, data: UserUpdate) -> User:
    user.display_name = data.display_name
    user.timezone = data.timezone
    db.commit()
    return user


def change_password(db: Session, user: User, data: PasswordChange) -> User:
    """Also signs out every other session."""
    _require_password(user, data.current_password)
    user.password_hash = hash_password(data.new_password)
    user.token_version += 1
    db.commit()
    return user


def delete_account(db: Session, user: User, password: str) -> None:
    _require_password(user, password)
    db.delete(user)
    db.commit()


def _require_password(user: User, password: str) -> None:
    # 422 rather than 401: the session itself is valid.
    if not verify_password(password, user.password_hash):
        raise RuleViolationError("The current password is incorrect.")
