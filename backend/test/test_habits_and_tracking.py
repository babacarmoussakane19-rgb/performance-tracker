"""Habits and daily tracking through the API. Today is Wednesday 2026-03-18."""

from collections.abc import Callable
from datetime import date
from typing import Any

import pytest
from conftest import Clock
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import HabitEntry, HabitSchedule

MakeHabit = Callable[..., dict[str, Any]]
Log = Callable[..., None]


def editable(habit: dict[str, Any], **changes: Any) -> dict[str, Any]:
    fields = (
        "name",
        "description",
        "icon",
        "color",
        "habit_type",
        "unit",
        "schedule",
        "reminder_enabled",
        "reminder_time",
    )
    return {**{field: habit[field] for field in fields}, **changes}


class TestHabits:
    @pytest.mark.parametrize(
        ("habit_type", "unit", "target"),
        [
            ("boolean", "", 1),
            ("quantitative", "pages", 20),
            ("duration", "minutes", 60),
            ("count", "sessions", 3),
            ("rating", "/10", 7),
        ],
    )
    def test_create_every_type(
        self, make_habit: MakeHabit, habit_type: str, unit: str, target: float
    ) -> None:
        habit = make_habit(habit_type=habit_type, unit=unit, schedule={"target_value": target})
        assert habit["habit_type"] == habit_type
        assert habit["unit"] == unit
        assert habit["schedule"]["target_value"] == target
        assert habit["is_active"] and not habit["has_entries"]

    @pytest.mark.parametrize(
        "fields",
        [
            {"name": "   "},
            {"habit_type": "mood"},
            {"habit_type": "duration", "unit": "pages"},
            {"schedule": {"frequency": "weekdays"}},
            {"schedule": {"frequency": "weekdays", "weekdays": [7]}},
            {"schedule": {"frequency": "times_per_week"}},
            {"schedule": {"frequency": "times_per_week", "times_per_week": 8}},
            {"schedule": {"frequency": "weekly_total"}},  # boolean
            {"habit_type": "rating", "schedule": {"target_value": 11}},
            {"habit_type": "quantitative", "schedule": {"target_value": 0}},
            {"reminder_enabled": True},
            {"start_date": "2026-03-19"},
        ],
    )
    def test_invalid_habits_are_refused(self, client: TestClient, fields: dict[str, Any]) -> None:
        payload = {"name": "Habit", "habit_type": "boolean", **fields}
        assert client.post("/api/habits", json=payload).status_code == 422

    def test_update_details(self, client: TestClient, make_habit: MakeHabit) -> None:
        habit = make_habit()
        category = client.get("/api/categories").json()[0]
        payload = editable(habit, name="Run", color="red", category_id=category["id"])
        updated = client.put(f"/api/habits/{habit['id']}", json=payload).json()
        assert (updated["name"], updated["color"]) == ("Run", "red")
        assert updated["category"]["id"] == category["id"]

    def test_changing_the_target_keeps_history(
        self, client: TestClient, make_habit: MakeHabit, log: Log, db: Session
    ) -> None:
        habit = make_habit(
            habit_type="quantitative",
            unit="pages",
            schedule={"target_value": 10},
            start_date="2026-03-16",
        )
        log(habit, {"2026-03-16": 10, "2026-03-17": 10})
        payload = editable(habit, schedule={"target_value": 20})
        updated = client.put(f"/api/habits/{habit['id']}", json=payload).json()
        assert updated["streak"]["current"] == 2
        assert updated["completion_rate"] == 100

        past = client.get("/api/tracking/2026-03-17").json()["items"][0]
        now = client.get("/api/tracking/2026-03-18").json()["items"][0]
        assert (past["target_value"], now["target_value"]) == (10, 20)

        # A second edit on the same day replaces the version instead of adding one.
        payload = editable(habit, schedule={"target_value": 30})
        client.put(f"/api/habits/{habit['id']}", json=payload)
        assert db.scalar(select(func.count()).select_from(HabitSchedule)) == 2

    def test_type_is_locked_once_used(
        self, client: TestClient, make_habit: MakeHabit, log: Log
    ) -> None:
        habit = make_habit()
        payload = editable(habit, habit_type="count", unit="sets")
        assert client.put(f"/api/habits/{habit['id']}", json=payload).status_code == 200
        log(habit, {"2026-03-17": 1})
        payload = editable(habit, habit_type="boolean")
        assert client.put(f"/api/habits/{habit['id']}", json=payload).status_code == 409

    def test_archive_pauses_and_restore_resumes(
        self, client: TestClient, make_habit: MakeHabit, log: Log, frozen: Clock
    ) -> None:
        habit = make_habit(start_date="2026-03-16")
        url = f"/api/habits/{habit['id']}"
        log(habit, {"2026-03-16": 1, "2026-03-17": 1})
        assert client.post(f"{url}/archive").json()["is_active"] is False
        assert client.get("/api/tracking/2026-03-18").json()["items"] == []

        frozen.today = date(2026, 3, 25)
        restored = client.post(f"{url}/restore").json()
        assert restored["is_active"] is True
        assert (restored["streak"]["current"], restored["streak"]["missed"]) == (2, 0)
        refused = client.put(f"{url}/entries/2026-03-20", json={"value": 1})
        assert refused.status_code == 422
        log(habit, {"2026-03-25": 1})
        assert client.get(url).json()["streak"]["current"] == 3

    def test_archive_and_restore_on_creation_day(
        self, client: TestClient, make_habit: MakeHabit, log: Log
    ) -> None:
        schedule = {"frequency": "weekdays", "weekdays": [2, 0]}
        habit = make_habit(start_date="2026-03-18", schedule=schedule)
        url = f"/api/habits/{habit['id']}"
        assert client.post(f"{url}/archive").json()["schedule"]["weekdays"] == [0, 2]
        assert client.post(f"{url}/restore").json()["schedule"]["weekdays"] == [0, 2]
        log(habit, {"2026-03-18": 1})
        client.post(f"{url}/archive")
        # What was already done today still counts.
        assert client.get("/api/tracking/2026-03-18").json()["summary"]["completed"] == 1
        assert client.post(f"{url}/restore").json()["is_active"] is True

    def test_editing_an_archived_habit_keeps_it_paused(
        self, client: TestClient, make_habit: MakeHabit
    ) -> None:
        habit = make_habit(habit_type="count", schedule={"target_value": 2})
        url = f"/api/habits/{habit['id']}"
        client.post(f"{url}/archive")
        updated = client.put(url, json=editable(habit, schedule={"target_value": 5})).json()
        assert updated["is_active"] is False
        assert client.get("/api/tracking/2026-03-18").json()["items"] == []
        assert client.post(f"{url}/restore").json()["schedule"]["target_value"] == 5

    def test_delete_removes_everything(
        self, client: TestClient, make_habit: MakeHabit, log: Log, db: Session
    ) -> None:
        habit = make_habit()
        log(habit, {"2026-03-17": 1})
        assert client.delete(f"/api/habits/{habit['id']}").status_code == 204
        assert client.get("/api/habits").json() == []
        assert db.scalar(select(func.count()).select_from(HabitEntry)) == 0

    def test_deleting_a_category_keeps_its_habits(
        self, client: TestClient, make_habit: MakeHabit
    ) -> None:
        category = client.post("/api/categories", json={"name": "Music"}).json()
        assert client.post("/api/categories", json={"name": "Music"}).status_code == 409
        habit = make_habit(category_id=category["id"])
        assert client.delete(f"/api/categories/{category['id']}").status_code == 204
        assert client.get(f"/api/habits/{habit['id']}").json()["category"] is None


class TestTracking:
    def test_partial_completion(self, client: TestClient, make_habit: MakeHabit, log: Log) -> None:
        habit = make_habit(habit_type="duration", unit="minutes", schedule={"target_value": 60})
        log(habit, {"2026-03-18": 45})
        day = client.get("/api/tracking/2026-03-18").json()
        assert day["items"][0]["completion_rate"] == 75
        assert day["items"][0]["is_successful"] is False
        assert day["summary"] == {
            "day": "2026-03-18",
            "scheduled": 1,
            "completed": 0,
            "completion_rate": 75,
            "minutes": 45,
        }

    def test_saving_twice_replaces_the_entry(
        self, client: TestClient, make_habit: MakeHabit, db: Session
    ) -> None:
        url = f"/api/habits/{make_habit(habit_type='count')['id']}/entries/2026-03-17"
        first = client.put(url, json={"value": 1, "note": "first"}).json()
        second = client.put(url, json={"value": 3, "note": "second"}).json()
        assert first["id"] == second["id"]
        assert (second["value"], second["note"]) == (3, "second")
        assert db.scalar(select(func.count()).select_from(HabitEntry)) == 1

    def test_database_refuses_duplicates(self, make_habit: MakeHabit, db: Session) -> None:
        habit_id = make_habit()["id"]
        for _ in range(2):
            db.add(HabitEntry(habit_id=habit_id, entry_date=date(2026, 3, 1), value=1))
        with pytest.raises(IntegrityError):
            db.flush()

    def test_delete_entry(self, client: TestClient, make_habit: MakeHabit, log: Log) -> None:
        habit = make_habit()
        log(habit, {"2026-03-17": 1})
        url = f"/api/habits/{habit['id']}/entries/2026-03-17"
        assert client.delete(url).status_code == 204
        assert client.delete(url).status_code == 404

    @pytest.mark.parametrize(
        ("habit", "day", "value"),
        [
            ({}, "2026-03-19", 1),  # future
            ({}, "2026-01-04", 1),  # before the habit started
            ({}, "2026-03-17", 2),
            ({"habit_type": "rating"}, "2026-03-17", 11),
            ({"habit_type": "duration", "unit": "hours"}, "2026-03-17", 25),
            ({"habit_type": "count"}, "2026-03-17", -1),
        ],
    )
    def test_invalid_entries_are_refused(
        self,
        client: TestClient,
        make_habit: MakeHabit,
        habit: dict[str, Any],
        day: str,
        value: float,
    ) -> None:
        habit_id = make_habit(**habit)["id"]
        response = client.put(f"/api/habits/{habit_id}/entries/{day}", json={"value": value})
        assert response.status_code == 422

    def test_day_lists_due_flexible_and_logged_habits(
        self, client: TestClient, make_habit: MakeHabit, log: Log
    ) -> None:
        make_habit(name="Daily")
        make_habit(name="Mondays", schedule={"frequency": "weekdays", "weekdays": [0]})
        flexible = make_habit(
            name="Gym", schedule={"frequency": "times_per_week", "times_per_week": 3}
        )
        log(flexible, {"2026-03-16": 1})
        items = client.get("/api/tracking/2026-03-18").json()["items"]
        assert [item["name"] for item in items] == ["Daily", "Gym"]
        assert items[1]["is_due"] is False
        assert items[1]["week"] == {"done": 1, "target": 3}
        monday = client.get("/api/tracking/2026-03-16").json()["items"]
        assert [item["name"] for item in monday] == ["Daily", "Mondays", "Gym"]

    def test_history_is_paginated_from_the_latest(
        self, client: TestClient, make_habit: MakeHabit, log: Log
    ) -> None:
        log(make_habit(), {f"2026-03-{n:02d}": 1 for n in range(1, 11)})
        page = client.get("/api/tracking/history?limit=3&offset=2").json()
        assert [entry["entry_date"] for entry in page] == [
            "2026-03-08",
            "2026-03-07",
            "2026-03-06",
        ]
