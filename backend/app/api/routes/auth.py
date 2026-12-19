from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.security import COOKIE_NAME, create_access_token
from app.models import User
from app.schemas.user import (
    AccountDelete,
    LoginRequest,
    PasswordChange,
    RegisterRequest,
    TokenResponse,
    UserRead,
    UserUpdate,
)
from app.services import auth

router = APIRouter(prefix="/auth", tags=["Account"])


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _start_session(response: Response, user: User) -> None:
    """httpOnly keeps the token away from scripts; SameSite=Lax blocks cross-site writes."""
    settings = get_settings()
    response.set_cookie(
        COOKIE_NAME,
        create_access_token(user.id, user.token_version),
        max_age=settings.access_token_minutes * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, response: Response, db: DbSession) -> UserRead:
    user = auth.register(db, data)
    _start_session(response, user)
    return UserRead.model_validate(user)


@router.post("/login")
def login(data: LoginRequest, request: Request, response: Response, db: DbSession) -> UserRead:
    user = auth.authenticate(db, data.email, data.password, _client(request))
    _start_session(response, user)
    return UserRead.model_validate(user)


@router.post("/token", summary="Bearer token for API clients and Swagger")
def token(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], request: Request, db: DbSession
) -> TokenResponse:
    user = auth.authenticate(db, form.username, form.password, _client(request))
    return TokenResponse(access_token=create_access_token(user.id, user.token_version))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")


@router.get("/me")
def read_profile(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)


@router.put("/me")
def update_profile(data: UserUpdate, user: CurrentUser, db: DbSession) -> UserRead:
    return UserRead.model_validate(auth.update_profile(db, user, data))


@router.post("/me/password")
def change_password(
    data: PasswordChange, user: CurrentUser, response: Response, db: DbSession
) -> UserRead:
    """Signs out every other session and renews this one."""
    user = auth.change_password(db, user, data)
    _start_session(response, user)
    return UserRead.model_validate(user)


@router.post("/me/delete", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    data: AccountDelete, user: CurrentUser, response: Response, db: DbSession
) -> None:
    auth.delete_account(db, user, data.password)
    response.delete_cookie(COOKIE_NAME, path="/")
