"""Statistics, reports, goals and isolation. Today is Wednesday 2026-03-18."""

from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import pytest
from conftest import Clock
from fastapi.testclient import TestClient

MakeHabit = Callable[..., dict[str, Any]]
Log = Callable[..., None]


def days(start: str, count: int, value: float = 1) -> dict[str, float]:
    first = date.fromisoformat(start)
    return {(first + timedelta(days=n)).isoformat(): value for n in range(count)}


class TestAnalytics:
    def test_new_user_gets_nulls_rather_than_zeros(self, client: TestClient) -> None:
        data = client.get("/api/dashboard").json()
        assert data["consistency"]["performance"] is None
        assert data["today"]["completion_rate"] is None
        assert data["week"]["comparison"]["available"] is False
        assert data["insights"] == [] and data["recent"] == []

    def test_weekly_statistics(self, client: TestClient, make_habit: MakeHabit, log: Log) -> None:
        study = make_habit(habit_type="duration", unit="minutes", schedule={"target_value": 60})
        # Week of March 9: 5 full days, one at half. The week before: 3 full days.
        log(study, {**days("2026-03-09", 5, 60), "2026-03-14": 30})
        log(study, days("2026-03-02", 3, 60))
        week = client.get("/api/analytics/period/week?day=2026-03-11").json()
        assert week["period"] == {"start": "2026-03-09", "end": "2026-03-15"}
        assert week["score"]["expected"] == 7
        assert week["score"]["successes"] == 5
        assert week["score"]["completion_rate"] == pytest.approx(78.6)
        assert week["score"]["performance"] == pytest.approx(0.6 * 78.6 + 0.4 * 71.4, abs=0.1)
        assert week["minutes"] == 330
        assert len(week["days"]) == 7
        assert week["comparison"]["completion_delta"] == pytest.approx(78.6 - 42.9, abs=0.1)
        assert week["comparison"]["minutes_delta"] == 150

    def test_monthly_statistics(self, client: TestClient, make_habit: MakeHabit, log: Log) -> None:
        good = make_habit(name="Good", start_date="2026-01-01")
        bad = make_habit(name="Bad", start_date="2026-01-01")
        log(good, days("2026-01-01", 59))
        log(bad, days("2026-02-01", 7))
        month = client.get("/api/analytics/period/month?day=2026-02-10").json()
        assert month["period"] == {"start": "2026-02-01", "end": "2026-02-28"}
        assert [h["name"] for h in month["habits"]] == ["Good", "Bad"]
        assert month["habits"][0]["score"]["completion_rate"] == 100
        assert month["habits"][1]["score"]["completion_rate"] == 25
        assert month["score"]["completion_rate"] == 62.5
        assert month["comparison"]["completion_delta"] == 12.5
        assert month["trend"] == "declining"

    def test_custom_range(self, client: TestClient, make_habit: MakeHabit, log: Log) -> None:
        log(make_habit(), days("2026-03-01", 10))
        data = client.get("/api/analytics/overview?start=2026-03-05&end=2026-03-14").json()
        assert data["score"]["completion_rate"] == 60
        for query in (
            "start=2026-03-10&end=2026-03-01",
            "start=2024-01-01&end=2026-03-01",
            "start=2026-04-01&end=2026-04-02",
        ):
            assert client.get(f"/api/analytics/overview?{query}").status_code == 422

    def test_habit_analytics(self, client: TestClient, make_habit: MakeHabit, log: Log) -> None:
        habit = make_habit(habit_type="quantitative", unit="pages", schedule={"target_value": 20})
        log(habit, {"2026-03-14": 10, "2026-03-15": 30, "2026-03-16": 20, "2026-03-17": 20})
        data = client.get(
            f"/api/analytics/habits/{habit['id']}?start=2026-03-12&end=2026-03-18"
        ).json()
        assert (data["average"], data["maximum"], data["total"]) == (20, 30, 80)
        assert data["logged_days"] == 4
        assert data["streak"]["current"] == 3
        assert data["score"]["completion_rate"] == pytest.approx(100 * 3.5 / 6, abs=0.1)
        assert data["days"][0] == {
            "day": "2026-03-12",
            "value": None,
            "target": 20,
            "is_due": True,
            "is_successful": False,
        }

    def test_dashboard(self, client: TestClient, make_habit: MakeHabit, log: Log) -> None:
        habit = make_habit(start_date="2026-03-01")
        log(habit, days("2026-03-01", 18))
        data = client.get("/api/dashboard").json()
        assert data["active_habits"] == 1
        assert data["total_entries"] == 18
        assert data["today"]["completion_rate"] == 100
        assert data["activity_streak"] == {"current": 18, "longest": 18}
        assert data["heatmap"][0]["day"] == "2025-09-22"  # a Monday
        assert data["heatmap"][-1]["day"] == "2026-03-18"
        assert len(data["recent"]) == 8


class TestReports:
    def test_generated_for_finished_periods_only(
        self, client: TestClient, make_habit: MakeHabit, log: Log
    ) -> None:
        log(make_habit(), days("2026-02-25", 22))
        weekly = client.get("/api/reports?period_type=week").json()
        assert [r["period"]["start"] for r in weekly] == [
            "2026-03-09",
            "2026-03-02",
            "2026-02-23",
        ]
        monthly = client.get("/api/reports?period_type=month").json()
        assert [r["period"]["start"] for r in monthly] == ["2026-02-01"]
        current = client.get("/api/reports/current/week").json()
        assert current["in_progress"] and current["id"] is None

    def test_content(self, client: TestClient, make_habit: MakeHabit, log: Log) -> None:
        good, weak = make_habit(name="Good"), make_habit(name="Weak")
        log(good, days("2026-03-02", 14))
        log(weak, {"2026-03-09": 1})
        goal = {"title": "Ten", "habit_id": good["id"], "goal_type": "total_sessions"}
        client.post("/api/goals", json={**goal, "target_value": 20, "start_date": "2026-03-02"})
        report_id = client.get("/api/reports?period_type=week").json()[0]["id"]
        payload = client.get(f"/api/reports/{report_id}").json()["payload"]
        assert [h["name"] for h in payload["best_habits"]] == ["Good"]
        assert [h["name"] for h in payload["needs_attention"]] == ["Weak"]
        assert payload["goals"][0]["percent"] == 70  # as of March 15
        assert payload["overview"]["comparison"]["available"] is True
        assert [p["period"]["start"] for p in payload["evolution"]] == [
            "2026-03-02",
            "2026-03-09",
        ]

    def test_editing_history_rebuilds_affected_reports(
        self, client: TestClient, make_habit: MakeHabit, log: Log
    ) -> None:
        habit = make_habit()
        log(habit, days("2026-03-02", 10))
        before = client.get("/api/reports?period_type=week").json()
        log(habit, {"2026-03-15": 1})
        after = client.get("/api/reports?period_type=week").json()
        assert after[0]["completion_rate"] > before[0]["completion_rate"]
        assert after[1] == before[1]  # the earlier week is untouched
        assert client.get(f"/api/reports/{before[0]['id']}").status_code == 404

    def test_pdf(self, client: TestClient, make_habit: MakeHabit, log: Log) -> None:
        log(make_habit(name="Café <b>& thé</b>"), days("2026-03-02", 14))
        report_id = client.get("/api/reports?period_type=week").json()[0]["id"]
        response = client.get(f"/api/reports/{report_id}/pdf")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert response.content.startswith(b"%PDF")


class TestGoals:
    def create(self, client: TestClient, habit: dict[str, Any], **fields: Any) -> Any:
        payload = {"title": "Goal", "habit_id": habit["id"], "start_date": "2026-03-01"}
        return client.post("/api/goals", json={**payload, **fields})

    def test_progress_and_milestones(
        self, client: TestClient, make_habit: MakeHabit, log: Log
    ) -> None:
        habit = make_habit()
        log(habit, days("2026-03-01", 5))
        goal = self.create(client, habit, goal_type="total_sessions", target_value=10).json()
        assert (goal["value"], goal["percent"], goal["status"]) == (5, 50, "active")
        reached = [(m["target_value"], m["reached_on"]) for m in goal["milestones"]]
        assert reached == [(3, "2026-03-03"), (5, "2026-03-05"), (8, None), (10, None)]

        log(habit, days("2026-03-06", 5))
        goal = client.get(f"/api/goals/{goal['id']}").json()
        assert (goal["status"], goal["achieved_on"]) == ("achieved", "2026-03-10")

    def test_custom_milestones(self, client: TestClient, make_habit: MakeHabit) -> None:
        goal = self.create(client, make_habit(), goal_type="streak", target_value=30).json()
        url = f"/api/goals/{goal['id']}/milestones"
        goal = client.post(url, json={"title": "One week", "target_value": 7}).json()
        assert [m["target_value"] for m in goal["milestones"]] == [7, 8, 15, 23, 30]
        again = client.post(url, json={"title": "Again", "target_value": 7})
        beyond = client.post(url, json={"title": "Beyond", "target_value": 31})
        assert (again.status_code, beyond.status_code) == (409, 422)
        goal = client.delete(f"{url}/{goal['milestones'][0]['id']}").json()
        assert len(goal["milestones"]) == 4

    def test_update(self, client: TestClient, make_habit: MakeHabit) -> None:
        goal = self.create(client, make_habit(), goal_type="streak", target_value=30).json()
        url = f"/api/goals/{goal['id']}"
        updated = client.put(url, json={"title": "Longer", "target_value": 100}).json()
        assert updated["title"] == "Longer"
        assert updated["milestones"][-1]["target_value"] == 100
        assert client.put(url, json={"title": "x", "target_value": 2.5}).status_code == 422
        assert client.delete(url).status_code == 204

    @pytest.mark.parametrize(
        "fields",
        [
            {"goal_type": "weekly_sessions", "target_value": 4},
            {"goal_type": "weekly_sessions", "target_value": 8, "target_periods": 4},
            {"goal_type": "total_value", "target_value": 100},  # yes/no habit
            {"goal_type": "streak", "target_value": 5, "deadline": "2026-02-01"},
            {"goal_type": "streak", "target_value": 5, "start_date": "2026-04-01"},
        ],
    )
    def test_invalid_goals(
        self, client: TestClient, make_habit: MakeHabit, fields: dict[str, Any]
    ) -> None:
        assert self.create(client, make_habit(), **fields).status_code == 422


def test_users_cannot_reach_each_other(
    client: TestClient,
    make_habit: MakeHabit,
    log: Log,
    sign_up: Callable[[str], TestClient],
    frozen: Clock,
) -> None:
    category = client.get("/api/categories").json()[0]
    habit = make_habit(category_id=category["id"])
    log(habit, days("2026-03-02", 14))
    goal_fields = {"title": "G", "habit_id": habit["id"], "target_value": 9}
    goal = client.post("/api/goals", json={**goal_fields, "goal_type": "streak"}).json()
    report = client.get("/api/reports?period_type=week").json()[0]

    intruder = sign_up("intruder@example.com")
    habit_url, goal_url = f"/api/habits/{habit['id']}", f"/api/goals/{goal['id']}"
    body = {"name": "Stolen", "habit_type": "boolean"}
    milestone = f"{goal_url}/milestones"
    attempts: list[tuple[str, str, Any]] = [
        ("GET", habit_url, None),
        ("PUT", habit_url, body),
        ("DELETE", habit_url, None),
        ("POST", f"{habit_url}/archive", None),
        ("POST", f"{habit_url}/restore", None),
        ("PUT", f"{habit_url}/entries/2026-03-17", {"value": 0}),
        ("DELETE", f"{habit_url}/entries/2026-03-10", None),
        ("GET", f"/api/analytics/habits/{habit['id']}?start=2026-03-01&end=2026-03-10", None),
        ("GET", goal_url, None),
        ("PUT", goal_url, {"title": "x", "target_value": 1}),
        ("DELETE", goal_url, None),
        ("POST", milestone, {"title": "x", "target_value": 1}),
        ("DELETE", f"{milestone}/{goal['milestones'][0]['id']}", None),
        ("POST", "/api/goals", {**goal_fields, "goal_type": "streak"}),
        ("GET", f"/api/reports/{report['id']}", None),
        ("GET", f"/api/reports/{report['id']}/pdf", None),
        ("PUT", f"/api/categories/{category['id']}", {"name": "x"}),
        ("DELETE", f"/api/categories/{category['id']}", None),
        ("POST", "/api/habits", {**body, "category_id": category["id"]}),
    ]
    for method, url, payload in attempts:
        response = intruder.request(method, url, json=payload)
        assert response.status_code == 404, f"{method} {url} -> {response.status_code}"

    assert intruder.get("/api/habits").json() == []
    assert intruder.get("/api/goals").json() == []
    assert intruder.get("/api/reports?period_type=week").json() == []
    assert intruder.get("/api/tracking/history").json() == []
    assert intruder.get(f"/api/tracking/history?habit_id={habit['id']}").json() == []
    assert intruder.get("/api/dashboard").json()["total_entries"] == 0
    assert client.get(habit_url).json()["streak"]["longest"] == 14
