"""Renders a report as a one- or two-page A4 PDF."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.analytics import HabitScoreRead, ReportRead
from app.services.reports import format_minutes

INK = colors.HexColor("#16201c")
MUTED = colors.HexColor("#5d6b65")
LINE = colors.HexColor("#dfe5e1")
ACCENT = colors.HexColor("#0f6b50")
WIDTH = A4[0] - 40 * mm - 12  # page margins, then the 6 pt padding of the text frame


def _register_fonts() -> tuple[str, str]:
    """Vera ships with reportlab and covers Western accents, unlike bare Helvetica."""
    if "Vera" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("Vera", "Vera.ttf"))
        pdfmetrics.registerFont(TTFont("VeraBd", "VeraBd.ttf"))
    return "Vera", "VeraBd"


def _percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.0f}%"


def render_report(report: ReportRead, owner: str) -> bytes:
    regular, bold = _register_fonts()
    title = ParagraphStyle("title", fontName=bold, fontSize=18, leading=24, textColor=INK)
    heading = ParagraphStyle(
        "heading",
        fontName=bold,
        fontSize=11,
        leading=16,
        textColor=INK,
        spaceBefore=14,
        spaceAfter=5,
    )
    body = ParagraphStyle("body", fontName=regular, fontSize=9, leading=14, textColor=INK)
    muted = ParagraphStyle("muted", parent=body, textColor=MUTED)

    payload = report.payload
    overview = payload.overview
    kind = "Weekly" if report.period_type == "week" else "Monthly"
    start, end = report.period.start, report.period.end
    span = f"{start.day} {start:%B %Y} to {end.day} {end:%B %Y}"
    if report.in_progress:
        span += " (in progress)"
    change = overview.comparison
    delta = (
        f"{change.performance_delta:+.0f} points"
        if change.available and change.performance_delta is not None
        else "n/a"
    )

    story: list[Flowable] = [
        Paragraph(f"{kind} performance report", title),
        Paragraph(f"{escape(owner)}, {span}", muted),
        Spacer(1, 10),
        _figures(
            [
                ("Performance", _percent(overview.score.performance)),
                (f"Vs previous {report.period_type}", delta),
                (
                    "Completed",
                    f"{overview.score.successes:.0f} of {overview.score.expected:.0f}",
                ),
                ("Time invested", format_minutes(overview.minutes)),
            ],
            regular,
            bold,
        ),
    ]
    if not change.available:
        story += [Spacer(1, 4), Paragraph(f"No comparison: {change.reason}", muted)]
    if payload.highlights:
        story.append(Paragraph("Highlights", heading))
        story += [Paragraph(f"•  {escape(line)}", body) for line in payload.highlights]
    if len(payload.evolution) > 1:
        story.append(Paragraph("Performance by period", heading))
        story.append(_evolution_chart(report, regular))
    if overview.habits:
        story.append(Paragraph("Habit ranking", heading))
        story.append(_habit_table(overview.habits, body, regular, bold))
    if payload.needs_attention:
        names = ", ".join(escape(item.name) for item in payload.needs_attention)
        story.append(Paragraph("Needs attention", heading))
        story.append(Paragraph(names, body))
    if payload.goals:
        story.append(Paragraph("Goals at the end of the period", heading))
        story += [
            Paragraph(
                f"{escape(goal.title)} ({escape(goal.habit_name)}): "
                f"{goal.percent:.0f}%, {goal.status}",
                body,
            )
            for goal in payload.goals
        ]
    story += [
        Spacer(1, 16),
        Paragraph(
            "Performance = 60% completion rate (partial progress counts) + 40% consistency "
            "(targets reached).",
            muted,
        ),
    ]

    buffer = BytesIO()
    SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"{kind} performance report",
        author="Personal Performance Tracker",
    ).build(story)
    return buffer.getvalue()


def _figures(items: list[tuple[str, str]], regular: str, bold: str) -> Table:
    table = Table(
        [[value for _, value in items], [label for label, _ in items]],
        colWidths=[WIDTH / len(items)] * len(items),
    )
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, 0), bold, 15, 19),
                ("FONT", (0, 1), (-1, 1), regular, 8, 11),
                ("TEXTCOLOR", (0, 0), (-1, 0), INK),
                ("TEXTCOLOR", (0, 1), (-1, 1), MUTED),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("LINEABOVE", (0, 0), (-1, 0), 0.7, LINE),
                ("LINEBELOW", (0, 1), (-1, 1), 0.7, LINE),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
            ]
        )
    )
    return table


def _evolution_chart(report: ReportRead, font: str) -> Drawing:
    height, base = 92, 16
    points = report.payload.evolution
    drawing = Drawing(WIDTH, height)
    slot = WIDTH / max(len(points), 6)
    for index, point in enumerate(points):
        x = index * slot
        value = point.performance or 0
        bar = value / 100 * (height - base - 14)
        is_current = point.period.start == report.period.start
        fill = ACCENT if is_current else colors.HexColor("#a9c9bc")
        drawing.add(Rect(x, base, 28, max(bar, 0.5), fillColor=fill, strokeColor=None))
        label = (
            f"{point.period.start:%d %b}"
            if report.period_type == "week"
            else (f"{point.period.start:%b %Y}")
        )
        drawing.add(String(x, 4, label, fontName=font, fontSize=7, fillColor=MUTED))
        drawing.add(
            String(
                x,
                base + bar + 4,
                _percent(point.performance),
                fontName=font,
                fontSize=7.5,
                fillColor=INK,
            )
        )
    return drawing


def _habit_table(
    habits: list[HabitScoreRead], body: ParagraphStyle, regular: str, bold: str
) -> Table:
    rows: list[list[str | Paragraph]] = [
        ["Habit", "Performance", "Completion", "Targets met", "Time"]
    ]
    for item in habits:
        rows.append(
            [
                Paragraph(escape(item.name), body),
                _percent(item.score.performance),
                _percent(item.score.completion_rate),
                f"{item.score.successes:.0f} of {item.score.expected:.0f}",
                format_minutes(item.minutes) if item.minutes else "-",
            ]
        )
    table = Table(rows, colWidths=[WIDTH * 0.4] + [WIDTH * 0.15] * 4, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, 0), bold, 8),
                ("FONT", (0, 1), (-1, -1), regular, 9),
                ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
                ("TEXTCOLOR", (0, 1), (-1, -1), INK),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (0, -1), 0),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
            ]
        )
    )
    return table
