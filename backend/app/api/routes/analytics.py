from datetime import date

from fastapi import APIRouter, Response

from app.api.deps import CurrentUser, DbSession
from app.schemas.analytics import (
    DashboardRead,
    HabitAnalytics,
    InsightRead,
    OverviewRead,
    ReportRead,
    ReportSummary,
)
from app.schemas.common import PeriodType
from app.services import analytics, reports
from app.services.pdf import render_report

router = APIRouter(tags=["Analytics"])


@router.get("/dashboard")
def get_dashboard(user: CurrentUser, db: DbSession) -> DashboardRead:
    return analytics.get_dashboard(db, user)


@router.get("/insights")
def get_insights(user: CurrentUser, db: DbSession) -> list[InsightRead]:
    return analytics.get_insights(db, user)


@router.get("/analytics/overview")
def get_overview(start: date, end: date, user: CurrentUser, db: DbSession) -> OverviewRead:
    """Any range up to a year, compared with the range of equal length before it."""
    return analytics.get_overview(db, user, start, end)


@router.get("/analytics/period/{period_type}")
def get_period_overview(
    period_type: PeriodType, user: CurrentUser, db: DbSession, day: date | None = None
) -> OverviewRead:
    """The calendar week or month containing ``day`` (default: today)."""
    return analytics.get_period_overview(db, user, period_type, day)


@router.get("/analytics/habits/{habit_id}")
def get_habit_analytics(
    habit_id: int, start: date, end: date, user: CurrentUser, db: DbSession
) -> HabitAnalytics:
    return analytics.get_habit_analytics(db, user, habit_id, start, end)


@router.get("/reports", tags=["Reports"])
def list_reports(period_type: PeriodType, user: CurrentUser, db: DbSession) -> list[ReportSummary]:
    """Finished periods, most recent first. Missing reports are generated on the fly."""
    return reports.list_reports(db, user, period_type)


@router.get("/reports/current/{period_type}", tags=["Reports"])
def get_current_report(period_type: PeriodType, user: CurrentUser, db: DbSession) -> ReportRead:
    return reports.preview_current(db, user, period_type)


@router.get("/reports/{report_id}", tags=["Reports"])
def get_report(report_id: int, user: CurrentUser, db: DbSession) -> ReportRead:
    return reports.get_report(db, user, report_id)


@router.get(
    "/reports/{report_id}/pdf",
    tags=["Reports"],
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_report(report_id: int, user: CurrentUser, db: DbSession) -> Response:
    report = reports.get_report(db, user, report_id)
    filename = f"report-{report.period_type}-{report.period.start.isoformat()}.pdf"
    return Response(
        render_report(report, user.display_name),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
