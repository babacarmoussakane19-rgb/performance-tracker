from datetime import datetime
from typing import Annotated
from zoneinfo import available_timezones

from pydantic import AfterValidator, EmailStr, Field

from app.schemas.common import Name, Schema


def _known_timezone(value: str) -> str:
    if value not in available_timezones():
        raise ValueError("Unknown timezone")
    return value


Timezone = Annotated[str, AfterValidator(_known_timezone)]
LowercaseEmail = Annotated[EmailStr, AfterValidator(str.lower)]
# The upper bound stops oversized inputs from being fed to the password hash.
NewPassword = Annotated[str, Field(min_length=10, max_length=128)]


class RegisterRequest(Schema):
    email: LowercaseEmail
    password: NewPassword
    display_name: Annotated[Name, Field(max_length=80)]
    timezone: Timezone = "UTC"


class LoginRequest(Schema):
    email: LowercaseEmail
    password: Annotated[str, Field(max_length=128)]


class TokenResponse(Schema):
    access_token: str
    token_type: str = "bearer"


class UserRead(Schema):
    id: int
    email: str
    display_name: str
    timezone: str
    created_at: datetime


class UserUpdate(Schema):
    display_name: Annotated[Name, Field(max_length=80)]
    timezone: Timezone


class PasswordChange(Schema):
    current_password: Annotated[str, Field(max_length=128)]
    new_password: NewPassword


class AccountDelete(Schema):
    password: Annotated[str, Field(max_length=128)]
