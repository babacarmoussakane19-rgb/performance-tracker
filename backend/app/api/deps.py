from typing import Annotated

from fastapi import Cookie, Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AuthenticationError
from app.core.security import COOKIE_NAME, decode_access_token
from app.models import User

DbSession = Annotated[Session, Depends(get_db)]
bearer = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)


def get_current_user(
    db: DbSession,
    header_token: Annotated[str | None, Depends(bearer)],
    cookie_token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None,
) -> User:
    """Accepts the browser's httpOnly cookie or an ``Authorization: Bearer`` header."""
    token = header_token or cookie_token
    if not token:
        raise AuthenticationError("Sign in to continue.")
    user_id, token_version = decode_access_token(token)
    user = db.get(User, user_id)
    if user is None or user.token_version != token_version:
        raise AuthenticationError("Your session is invalid or has expired.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
