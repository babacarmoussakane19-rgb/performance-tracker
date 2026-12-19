"""Test setup: a dedicated PostgreSQL database, rolled back after every test."""

import os
from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path
from typing import Any

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg2://tracker@127.0.0.1:5433/performance_tracker_test",
)
# Set before the application is imported, so it can never reach another database.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["JWT_SECRET"] = "test-only-secret-that-is-long-enough-to-pass"
os.environ["COOKIE_SECURE"] = "false"

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import login_throttle
from app.main import app
from app.services import clock

TODAY = date(2026, 3, 18)  # a Wednesday


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    name = make_url(TEST_DATABASE_URL).database or ""
    assert name.endswith("_test"), "Tests wipe their database: its name must end with _test"
    engine = create_engine(TEST_DATABASE_URL)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    # The real migrations build the schema, so they are tested too.
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    config.attributes["configure_logger"] = False
    command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    """Commits made by the application become savepoints of one outer transaction."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(
            connection, join_transaction_mode="create_savepoint", expire_on_commit=False
        ) as session:
            yield session
        transaction.rollback()


class Clock:
    """Freezes "today"; tests may move it."""

    today = TODAY


@pytest.fixture
def frozen(monkeypatch: pytest.MonkeyPatch) -> Clock:
    state = Clock()
    monkeypatch.setattr(clock, "today_in", lambda _tz: state.today)
    return state


@pytest.fixture
def new_client(db: Session, frozen: Clock) -> Iterator[Callable[[], TestClient]]:
    def override() -> Iterator[Session]:
        # A fresh identity map per request, as in production.
        db.expire_all()
        yield db

    app.dependency_overrides[get_db] = override
    login_throttle.clear()
    yield lambda: TestClient(app)
    app.dependency_overrides.clear()


PASSWORD = "correct horse battery"


@pytest.fixture
def sign_up(new_client: Callable[[], TestClient]) -> Callable[[str], TestClient]:
    def _sign_up(email: str) -> TestClient:
        client = new_client()
        response = client.post(
            "/api/auth/register",
            json={"email": email, "password": PASSWORD, "display_name": "Test"},
        )
        assert response.status_code == 201, response.text
        return client

    return _sign_up


@pytest.fixture
def client(sign_up: Callable[[str], TestClient]) -> TestClient:
    return sign_up("owner@example.com")


@pytest.fixture
def make_habit(client: TestClient) -> Callable[..., dict[str, Any]]:
    """``make_habit(habit_type="duration", unit="minutes", schedule={...})``"""

    def _make(**fields: Any) -> dict[str, Any]:
        payload = {
            "name": "Habit",
            "habit_type": "boolean",
            "start_date": "2026-01-05",
            **fields,
        }
        response = client.post("/api/habits", json=payload)
        assert response.status_code == 201, response.text
        return response.json()

    return _make


@pytest.fixture
def log(client: TestClient) -> Callable[..., None]:
    """``log(habit, {"2026-03-01": 30, ...})``"""

    def _log(habit: dict[str, Any], entries: dict[str, float]) -> None:
        for day, value in entries.items():
            response = client.put(f"/api/habits/{habit['id']}/entries/{day}", json={"value": value})
            assert response.status_code == 200, response.text

    return _log
