from collections.abc import Callable
from datetime import timedelta

import jwt
import pytest
from conftest import PASSWORD
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.main import app
from app.models import User

OWNER = {"email": "owner@example.com", "password": PASSWORD}


def test_register_opens_an_http_only_session(new_client: Callable[[], TestClient]) -> None:
    client = new_client()
    response = client.post(
        "/api/auth/register",
        json={"email": "New@Example.com", "password": PASSWORD, "display_name": " Ada "},
    )
    assert response.status_code == 201
    assert response.json()["email"] == "new@example.com"
    assert response.json()["display_name"] == "Ada"
    assert "password" not in response.text
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert client.get("/api/auth/me").status_code == 200
    assert len(client.get("/api/categories").json()) == 5


def test_password_is_hashed(client: TestClient, db: Session) -> None:
    stored = db.scalar(select(User.password_hash))
    assert stored is not None and stored.startswith("$argon2id$")


@pytest.mark.parametrize(
    "change",
    [{"password": "short"}, {"email": "nope"}, {"timezone": "Mars/Base"}, {"display_name": " "}],
)
def test_register_validation(new_client: Callable[[], TestClient], change: dict[str, str]) -> None:
    payload = {"email": "a@example.com", "password": PASSWORD, "display_name": "A", **change}
    assert new_client().post("/api/auth/register", json=payload).status_code == 422


def test_email_is_unique_whatever_the_case(
    client: TestClient, new_client: Callable[[], TestClient]
) -> None:
    payload = {"email": "OWNER@example.com", "password": PASSWORD, "display_name": "B"}
    assert new_client().post("/api/auth/register", json=payload).status_code == 409


def test_login_failures_look_the_same(
    client: TestClient, new_client: Callable[[], TestClient]
) -> None:
    other = new_client()
    wrong = other.post("/api/auth/login", json={**OWNER, "password": "wrong"})
    unknown = other.post("/api/auth/login", json={**OWNER, "email": "ghost@example.com"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert other.post("/api/auth/login", json=OWNER).status_code == 200


def test_login_is_throttled(client: TestClient, new_client: Callable[[], TestClient]) -> None:
    other = new_client()
    for _ in range(10):
        other.post("/api/auth/login", json={**OWNER, "password": "wrong"})
    assert other.post("/api/auth/login", json=OWNER).status_code == 429


def test_bearer_token(client: TestClient, new_client: Callable[[], TestClient]) -> None:
    other = new_client()
    token = other.post(
        "/api/auth/token", data={"username": OWNER["email"], "password": PASSWORD}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert other.get("/api/auth/me", headers=headers).status_code == 200


def test_forged_and_expired_tokens_are_rejected(
    client: TestClient, new_client: Callable[[], TestClient]
) -> None:
    claims = {"sub": "1", "ver": 0}
    import datetime as dt

    now = dt.datetime.now(dt.timezone.utc)
    secret = get_settings().jwt_secret
    tokens = [
        "garbage",
        jwt.encode({**claims, "exp": now + timedelta(hours=1)}, "x" * 40, algorithm="HS256"),
        jwt.encode({**claims, "exp": now - timedelta(hours=1)}, secret, algorithm="HS256"),
        jwt.encode({**claims, "exp": now + timedelta(hours=1)}, None, algorithm="none"),
        jwt.encode(claims, secret, algorithm="HS256"),
    ]
    other = new_client()
    for token in tokens:
        response = other.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401


def test_changing_password_revokes_other_sessions(
    client: TestClient, new_client: Callable[[], TestClient]
) -> None:
    other = new_client()
    other.post("/api/auth/login", json=OWNER)
    change = {"current_password": PASSWORD, "new_password": "another long password"}
    assert client.post("/api/auth/me/password", json=change).status_code == 200
    assert client.get("/api/auth/me").status_code == 200
    assert other.get("/api/auth/me").status_code == 401


def test_logout(client: TestClient) -> None:
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401


def test_delete_account_needs_the_password(client: TestClient, db: Session) -> None:
    assert client.post("/api/auth/me/delete", json={"password": "wrong"}).status_code == 422
    assert client.post("/api/auth/me/delete", json={"password": PASSWORD}).status_code == 204
    assert db.scalar(select(User)) is None


def test_every_route_is_protected_except_the_public_ones(
    new_client: Callable[[], TestClient],
) -> None:
    """Walks the OpenAPI schema, so a new unprotected route fails this test."""
    public = {
        "/",
        "/api/health/live",
        "/api/health/ready",
        "/api/auth/register",
        "/api/auth/login",
        "/api/auth/token",
        "/api/auth/logout",
    }
    client = new_client()
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        if path in public:
            continue
        url = path.replace("{day}", "2026-03-01").replace("{period_type}", "week")
        for name in ("habit_id", "goal_id", "category_id", "report_id", "milestone_id"):
            url = url.replace("{" + name + "}", "1")
        for method in methods:
            assert client.request(method, url).status_code == 401, f"{method} {path}"
            checked += 1
    assert checked > 25


def test_health(new_client: Callable[[], TestClient]) -> None:
    assert new_client().get("/api/health/ready").json() == {"status": "ok", "database": "ok"}
    assert new_client().get("/").json()["status"] == "running"
