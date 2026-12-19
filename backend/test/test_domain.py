"""The rules themselves, without database or HTTP. 2026-03-16 is a Monday."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app.domain.analytics import build_overview, compare
from app.domain.calendar import DateRange, month_of, preceding_range, today_in, week_of
from app.domain.goals import GoalSpec, evaluate_goal
from app.domain.history import HabitHistory, Plan
from app.domain.insights import generate_insights
from app.domain.scoring import score_habit, summarise_day
from app.domain.streaks import activity_streak, summarise_streaks

MONDAY = date(2026, 3, 2)
WEEK = DateRange(MONDAY, MONDAY + timedelta(days=6))
AFTER = MONDAY + timedelta(days=30)


def day(offset: int) -> date:
    return MONDAY + timedelta(days=offset)


def habit(
    entries: dict[int, float] | None = None,
    plans: list[Plan] | None = None,
    start: date = MONDAY,
    habit_type: str = "boolean",
    **plan: object,
) -> HabitHistory:
    """Entries are keyed by day offset from MONDAY."""
    return HabitHistory(
        id=1,
        name="Habit",
        habit_type=habit_type,
        unit="minutes" if habit_type == "duration" else "",
        color="blue",
        icon="target",
        start_date=start,
        is_active=True,
        plans=tuple(plans or [Plan(start, **{"frequency": "daily", **plan})]),  # type: ignore[arg-type]
        entries={day(offset): value for offset, value in (entries or {}).items()},
    )


class TestCalendar:
    def test_today_depends_on_the_user_timezone(self) -> None:
        now = datetime(2026, 3, 18, 23, 30, tzinfo=timezone.utc)
        assert today_in("America/New_York", now) == date(2026, 3, 18)
        assert today_in("Asia/Tokyo", now) == date(2026, 3, 19)

    def test_month_bounds_handle_leap_years_and_december(self) -> None:
        assert month_of(date(2028, 2, 10)).end == date(2028, 2, 29)
        assert month_of(date(2026, 12, 31)).end == date(2026, 12, 31)

    def test_iso_week_crosses_the_year(self) -> None:
        assert week_of(date(2027, 1, 1)) == DateRange(date(2026, 12, 28), date(2027, 1, 3))


class TestScoring:
    def test_partial_completion_is_not_boolean(self) -> None:
        item = habit({0: 45}, habit_type="duration", target=60)
        score = score_habit(item, DateRange(day(0), day(0)), AFTER)
        assert (score.completion_rate, score.consistency) == (75.0, 0.0)
        assert score.performance == 45.0  # 0.6 * 75 + 0.4 * 0

    def test_exceeding_the_target_earns_no_extra_credit(self) -> None:
        item = habit({0: 600, 1: 0}, target=60)
        assert score_habit(item, DateRange(day(0), day(1)), AFTER).completion_rate == 50.0

    def test_threshold_decides_success(self) -> None:
        for threshold, expected in [(1.0, 0.0), (0.75, 100.0)]:
            item = habit({0: 45}, target=60, threshold=threshold)
            score = score_habit(item, DateRange(day(0), day(0)), AFTER)
            assert score.consistency == expected

    def test_only_scheduled_weekdays_are_expected(self) -> None:
        item = habit({0: 1, 2: 1}, frequency="weekdays", weekdays=frozenset({0, 2, 4}))
        score = score_habit(item, WEEK, AFTER)
        assert (score.expected, score.successes) == (3, 2)

    def test_times_per_week_over_a_full_week(self) -> None:
        item = habit({1: 1, 3: 1, 5: 1}, frequency="times_per_week", times_per_week=4)
        score = score_habit(item, WEEK, AFTER)
        assert (round(score.expected, 6), score.successes) == (4, 3)

    def test_extra_sessions_do_not_rescue_another_week(self) -> None:
        item = habit(dict.fromkeys(range(6), 1), frequency="times_per_week", times_per_week=3)
        two_weeks = DateRange(day(0), day(13))
        assert score_habit(item, two_weeks, AFTER).completion_rate == 50.0

    def test_weekly_total_adds_up_days(self) -> None:
        item = habit({0: 60, 4: 45}, habit_type="duration", frequency="weekly_total", target=150)
        score = score_habit(item, WEEK, AFTER)
        assert (score.completion_rate, score.consistency) == (70.0, 0.0)

    def test_unfinished_today_is_left_out(self) -> None:
        item = habit({0: 1, 1: 1})
        assert score_habit(item, WEEK, day(2)).completion_rate == 100.0

    def test_nothing_scheduled_is_not_zero(self) -> None:
        item = habit(frequency="weekdays", weekdays=frozenset({0}))
        assert score_habit(item, DateRange(day(1), day(3)), AFTER).completion_rate is None

    def test_changing_the_target_keeps_past_scores(self) -> None:
        item = habit(
            {0: 10, 1: 10},
            plans=[Plan(day(0), "daily", target=10), Plan(day(1), "daily", target=20)],
        )
        assert score_habit(item, DateRange(day(0), day(0)), AFTER).completion_rate == 100.0
        assert score_habit(item, DateRange(day(1), day(1)), AFTER).completion_rate == 50.0

    def test_flexible_habits_only_count_on_days_they_are_logged(self) -> None:
        daily = habit({0: 1})
        flexible = habit({1: 1}, frequency="times_per_week", times_per_week=3)
        assert summarise_day([daily, flexible], day(0)).scheduled == 1
        assert summarise_day([daily, flexible], day(1)).scheduled == 2


class TestStreaks:
    def test_daily_streak(self) -> None:
        streak = summarise_streaks(habit({0: 1, 1: 1, 2: 1, 4: 1, 5: 1}), day(5))
        assert (streak.current, streak.longest, streak.missed) == (2, 3, 1)
        assert streak.successful_days == 5

    def test_today_does_not_break_the_streak_until_it_is_over(self) -> None:
        item = habit({0: 1, 1: 1})
        assert summarise_streaks(item, day(2)).current == 2
        assert summarise_streaks(item, day(3)).current == 0

    def test_unscheduled_days_do_not_break_the_streak(self) -> None:
        item = habit({0: 1, 2: 1, 4: 1, 7: 1}, frequency="weekdays", weekdays=frozenset({0, 2, 4}))
        assert summarise_streaks(item, day(8)).current == 4

    def test_missed_scheduled_day_breaks_the_streak(self) -> None:
        item = habit({0: 1, 4: 1}, frequency="weekdays", weekdays=frozenset({0, 2, 4}))
        assert summarise_streaks(item, day(5)).current == 1

    def test_extra_entry_on_an_unscheduled_day_changes_nothing(self) -> None:
        item = habit({0: 1, 1: 1}, frequency="weekdays", weekdays=frozenset({0}))
        assert summarise_streaks(item, day(1)).current == 1

    def test_partial_day_follows_the_threshold(self) -> None:
        entries = {0: 60.0, 1: 45.0, 2: 60.0}
        strict = habit(entries, target=60)
        lenient = habit(entries, target=60, threshold=0.75)
        assert summarise_streaks(strict, day(2)).current == 1
        assert summarise_streaks(lenient, day(2)).current == 3

    def test_weekly_streak_counts_weeks(self) -> None:
        entries = dict.fromkeys([0, 2, 4, 7, 8, 9, 14], 1.0)
        item = habit(entries, frequency="times_per_week", times_per_week=3)
        streak = summarise_streaks(item, day(15))  # third week still open
        assert (streak.current, streak.longest, streak.cadence) == (2, 2, "week")
        assert summarise_streaks(item, day(21)).current == 0

    def test_week_started_halfway_is_not_held_against_the_user(self) -> None:
        entries = {4: 1.0, 7: 1.0, 8: 1.0, 9: 1.0}
        item = habit(entries, start=day(4), frequency="times_per_week", times_per_week=3)
        streak = summarise_streaks(item, day(14))
        assert (streak.current, streak.missed) == (1, 0)

    def test_weekly_total_streak(self) -> None:
        item = habit({0: 100, 3: 50, 7: 149}, frequency="weekly_total", target=150)
        assert summarise_streaks(item, day(13)).current == 1
        assert summarise_streaks(item, day(14)).current == 0

    def test_pause_freezes_the_streak(self) -> None:
        item = habit(
            {0: 1, 1: 1, 5: 1},
            plans=[
                Plan(day(0), "daily"),
                Plan(day(2), "daily", paused=True),
                Plan(day(5), "daily"),
            ],
        )
        streak = summarise_streaks(item, day(5))
        assert (streak.current, streak.missed) == (3, 0)

    def test_switching_cadence_starts_a_new_streak(self) -> None:
        item = habit(
            dict.fromkeys(range(10), 1.0),
            plans=[Plan(day(0), "daily"), Plan(day(7), "times_per_week", times_per_week=3)],
        )
        streak = summarise_streaks(item, day(9))
        assert (streak.current, streak.longest, streak.cadence) == (1, 1, "week")

    def test_streak_across_a_daylight_saving_change(self) -> None:
        # Europe and the US both change clocks in March; dates must not skip or repeat.
        item = habit(dict.fromkeys(range(30), 1.0))
        assert summarise_streaks(item, day(29)).current == 30

    def test_activity_streak_survives_rest_days(self) -> None:
        weekdays = habit({0: 1, 4: 1}, frequency="weekdays", weekdays=frozenset({0, 4}))
        assert activity_streak([weekdays], day(5)) == (2, 2)
        assert activity_streak([weekdays], day(8)) == (0, 2)

    def test_no_habits(self) -> None:
        assert activity_streak([], MONDAY) == (0, 0)


class TestComparison:
    def test_compares_full_weeks(self) -> None:
        item = habit({**dict.fromkeys(range(7), 1.0), 7: 1.0, 8: 1.0})
        current = DateRange(day(7), day(13))
        result = compare([item], current, preceding_range(current), AFTER)
        assert result.available
        assert result.completion_delta == pytest.approx(200 / 7 - 100, abs=0.1)

    def test_week_in_progress_is_compared_with_the_same_days(self) -> None:
        item = habit(dict.fromkeys([0, 1, 2, 7, 8, 9], 1.0))
        result = compare([item], DateRange(day(7), day(13)), WEEK, day(9))
        assert result.previous == DateRange(day(0), day(2))
        assert result.completion_delta == 0

    @pytest.mark.parametrize("today", [day(5), day(8)])
    def test_silent_without_enough_history(self, today: date) -> None:
        item = habit({5: 1.0}, start=day(-60))
        result = compare([item], week_of(today), preceding_range(week_of(today)), today)
        assert not result.available
        assert result.completion_delta is None and result.reason

    def test_time_is_only_compared_with_a_fully_tracked_period(self) -> None:
        everything = {**dict.fromkeys(range(14), 30.0)}
        late_start = {n: v for n, v in everything.items() if n >= 2}
        for entries, expected in [(everything, 0), (late_start, None)]:
            item = habit(entries, habit_type="duration", target=30)
            result = compare([item], DateRange(day(7), day(13)), WEEK, AFTER)
            assert result.available
            assert result.minutes_delta == expected

    def test_trend_needs_two_weeks(self) -> None:
        item = habit(dict.fromkeys(range(7, 14), 1.0))
        long = build_overview([item], DateRange(day(0), day(13)), AFTER)
        short = build_overview([item], DateRange(day(0), day(6)), AFTER)
        assert (long.trend, short.trend) == ("improving", None)


class TestGoals:
    def evaluate(self, item: HabitHistory, today: int, kind: str, target: float, **kw: object):  # type: ignore[no-untyped-def]
        fields = {"target_periods": None, "start_date": MONDAY, "deadline": None, **kw}
        return evaluate_goal(GoalSpec(kind, target, **fields), item, day(today))  # type: ignore[arg-type]

    def test_total_sessions_and_milestone_dates(self) -> None:
        result = self.evaluate(habit({0: 1, 2: 1, 5: 1}), 6, "total_sessions", 4)
        assert (result.value, result.percent, result.status) == (3, 75.0, "active")
        assert result.reached_on(2) == day(2)
        assert result.reached_on(4) is None
        assert result.projected_on == day(6) + timedelta(days=3)

    def test_streak_goal_survives_a_later_break(self) -> None:
        result = self.evaluate(habit({0: 1, 1: 1, 2: 1}), 10, "streak", 3)
        assert (result.status, result.achieved_on) == ("achieved", day(2))
        assert result.current_period_value == 0

    def test_weekly_sessions_count_weeks(self) -> None:
        item = habit(dict.fromkeys([0, 1, 2, 3, 7, 8, 14], 1.0))
        result = self.evaluate(item, 15, "weekly_sessions", 4, target_periods=8)
        assert (result.value, result.required, result.current_period_value) == (1, 8, 1)

    def test_daily_value_counts_days(self) -> None:
        item = habit({0: 20, 1: 19, 2: 35}, habit_type="quantitative", target=20)
        result = self.evaluate(item, 2, "daily_value", 20, target_periods=30)
        assert (result.value, result.current_period_value) == (2, 35)

    def test_deadline(self) -> None:
        item = habit(dict.fromkeys(range(5), 1.0))
        result = self.evaluate(item, 6, "total_sessions", 5, deadline=day(3))
        assert (result.value, result.status) == (4, "overdue")

    def test_entries_before_the_goal_are_ignored(self) -> None:
        item = habit(dict.fromkeys(range(5), 1.0))
        assert self.evaluate(item, 6, "total_sessions", 5, start_date=day(3)).value == 2


class TestInsights:
    def test_silent_without_data(self) -> None:
        assert generate_insights([], MONDAY) == []
        assert generate_insights([habit()], day(1)) == []

    def test_reports_improvement(self) -> None:
        item = habit(dict.fromkeys([0, 2, *range(7, 14)], 1.0))
        insight = next(i for i in generate_insights([item], day(14)) if i.kind == "consistency")
        assert insight.tone == "positive"
        assert "29% to 100%" in insight.detail

    def test_below_weekly_target(self) -> None:
        item = habit(
            dict.fromkeys([0, 7, 14, 21], 1.0), frequency="times_per_week", times_per_week=4
        )
        insight = next(i for i in generate_insights([item], day(28)) if i.kind == "target")
        assert "1.0 sessions a week" in insight.detail

    def test_association_never_claims_causation(self) -> None:
        sport = habit(dict.fromkeys(range(0, 40, 2), 1.0))
        ratings = {n: (8.0 if n % 2 == 0 else 5.0) + (n % 3) * 0.2 for n in range(40)}
        sleep = habit(ratings, habit_type="rating", target=7)
        sleep = HabitHistory(**{**sleep.__dict__, "id": 2, "name": "Sleep"})
        insight = next(
            i for i in generate_insights([sport, sleep], day(40)) if i.kind == "association"
        )
        assert "does not show one causes the other" in insight.detail
