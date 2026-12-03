"""ReportLab PDF generator with developer footer and page numbers."""

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from models.budget import Budget
from models.developer import DeveloperProfile
from models.trip import Trip
from services.report_generator import ReportGenerator
from utils.money import format_pkr, money_to_string, to_decimal


class PDFReportGenerator(ReportGenerator):
    """Builds professional multi-page PDFs with a footer on every page."""

    def __init__(self, page_compression: int = 0):
        self.page_compression = page_compression
        styles = getSampleStyleSheet()
        self.title_style = ParagraphStyle(
            "SLP Title",
            parent=styles["Title"],
            fontSize=20,
            spaceAfter=6,
            textColor=colors.HexColor("#1F3A5F"),
        )
        self.heading_style = ParagraphStyle(
            "SLP Heading",
            parent=styles["Heading2"],
            fontSize=13,
            spaceBefore=10,
            spaceAfter=6,
            textColor=colors.HexColor("#1F3A5F"),
        )
        self.body_style = ParagraphStyle(
            "SLP Body", parent=styles["BodyText"], fontSize=9, leading=13
        )
        self.small_style = ParagraphStyle(
            "SLP Small", parent=styles["BodyText"], fontSize=8, leading=11
        )

    def generate_trip_pdf(
        self,
        path: Path,
        trip: Trip,
        developer: DeveloperProfile,
        report_id: str,
        generated_at: str,
        destination_name: str | None = None,
    ) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        document = self._document(path, f"Trip Plan {trip.id}", developer)
        costs = trip.costs
        story = [
            Paragraph("Smart Life Planner", self.title_style),
            Paragraph("Pakistan Trip Plan", self.heading_style),
            Paragraph(
                f"Report ID: {escape(report_id)} &nbsp;|&nbsp; Generated: {escape(generated_at)}",
                self.body_style,
            ),
            Spacer(1, 6),
        ]
        story.append(
            self._table(
                [
                    ["Field", "Value"],
                    ["Destination", destination_name or self._destination_name(trip)],
                    ["Departure city", trip.inputs.departure_city],
                    ["Travellers", str(trip.inputs.travellers)],
                    ["Days", str(trip.inputs.days)],
                    ["Nights", str(trip.inputs.nights)],
                    ["Travel category", trip.inputs.travel_category],
                    ["Transportation preference", trip.inputs.transportation_preference],
                    ["Accommodation preference", trip.inputs.accommodation_preference],
                    ["Feasibility status", trip.feasibility["status"]],
                ]
            )
        )
        story.append(Paragraph("Cost Breakdown", self.heading_style))
        story.append(
            self._table(
                [
                    ["Item", "Amount"],
                    ["Transportation", format_pkr(costs.transportation)],
                    [
                        f"Accommodation ({costs.required_rooms} room(s))",
                        format_pkr(costs.accommodation),
                    ],
                    ["Food", format_pkr(costs.food)],
                    ["Activities", format_pkr(costs.activities)],
                    ["Miscellaneous", format_pkr(costs.miscellaneous)],
                    ["Pre-emergency subtotal", format_pkr(costs.pre_emergency_subtotal)],
                    ["Emergency allowance", format_pkr(costs.emergency_allowance)],
                    ["Total estimated cost", format_pkr(costs.total)],
                    [
                        "Cost per person",
                        format_pkr(to_decimal(trip.feasibility["cost_per_person"], "cost_per_person")),
                    ],
                    ["Available budget", format_pkr(trip.inputs.budget)],
                    [
                        "Remaining budget",
                        format_pkr(to_decimal(trip.feasibility["remaining_budget"], "remaining_budget")),
                    ],
                    ["Shortage", format_pkr(to_decimal(trip.feasibility["shortage"], "shortage"))],
                ]
            )
        )
        story.append(Paragraph("Day-Wise Itinerary", self.heading_style))
        story.append(
            Paragraph(
                "Itinerary suggestions are illustrative; verify timings, bookings, and local conditions.",
                self.small_style,
            )
        )
        for day in trip.itinerary:
            story.append(Paragraph(f"Day {day['day']}: {escape(day['title'])}", self.body_style))
            for item in day["items"]:
                if isinstance(item, dict):
                    time = str(item.get("time", "")).strip()
                    text = str(item.get("text", item.get("activity", ""))).strip()
                    label = f"{time} - {text}" if time else text
                else:
                    label = str(item)
                story.append(Paragraph(f"&bull; {escape(label)}", self.small_style))
            story.append(Spacer(1, 4))
        document.build(story, **self._footer_callbacks(developer))

    def generate_budget_pdf(
        self,
        path: Path,
        budget: Budget,
        developer: DeveloperProfile,
        report_id: str,
        generated_at: str,
    ) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        document = self._document(path, f"Budget Report {budget.id}", developer)
        summary = budget.summary_values()
        story = [
            Paragraph("Smart Life Planner", self.title_style),
            Paragraph("Monthly Financial Report", self.heading_style),
            Paragraph(
                f"Report ID: {escape(report_id)} &nbsp;|&nbsp; Generated: {escape(generated_at)}",
                self.body_style,
            ),
            Spacer(1, 6),
            self._table(
                [
                    ["Field", "Value"],
                    ["Budget month", budget.month],
                    ["Budget type", budget.type],
                    ["Total available amount", format_pkr(budget.available_amount)],
                ]
            ),
            Paragraph("Category Breakdown", self.heading_style),
        ]
        category_rows = [["Category", "Planned", "Actual", "Difference", "Status"]]
        for row in summary["category_breakdown"]:
            category_rows.append(
                [
                    row["name"],
                    format_pkr(row["planned"]),
                    format_pkr(row["actual"]),
                    format_pkr(row["difference"]),
                    "Overspent" if row["overspent"] else "Within plan",
                ]
            )
        story.append(self._table(category_rows))
        story.append(Paragraph("Summary", self.heading_style))
        overspending = ", ".join(summary["category_overspending"]) or "None"
        story.append(
            self._table(
                [
                    ["Metric", "Value"],
                    ["Total planned expenses", format_pkr(summary["planned_total"])],
                    ["Total actual expenses", format_pkr(summary["actual_total"])],
                    ["Unallocated amount", format_pkr(summary["unallocated"])],
                    ["Remaining balance", format_pkr(summary["remaining_cash"])],
                    ["Explicit savings transfers", format_pkr(summary["explicit_savings"])],
                    ["Savings", format_pkr(summary["savings"])],
                    ["Savings percentage", f"{summary['savings_percentage']:.2f}%"],
                    ["Overall overspending", "Yes" if summary["overall_overspent"] else "No"],
                    ["Over-allocated plan", "Yes" if summary["over_allocated"] else "No"],
                    ["Overspending categories", overspending],
                ]
            )
        )
        document.build(story, **self._footer_callbacks(developer))

    def _document(self, path: Path, title: str, developer: DeveloperProfile) -> SimpleDocTemplate:
        return SimpleDocTemplate(
            str(path),
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=25 * mm,
            title=title,
            author=developer.developer_name,
            pageCompression=self.page_compression,
        )

    def _footer_callbacks(self, developer: DeveloperProfile) -> dict:
        """Return build() keyword arguments that draw the footer on every page."""
        callback = self._footer_callback(developer)
        return {"onFirstPage": callback, "onLaterPages": callback}

    def _footer_callback(self, developer: DeveloperProfile):
        def draw_footer(canvas, doc):
            canvas.saveState()
            canvas.setFont("Helvetica", 8)
            canvas.setFillColor(colors.HexColor("#555555"))
            left = (
                f"{developer.developer_name} | GitHub: @{developer.github_username} "
                f"| {developer.email}"
            )
            canvas.drawString(18 * mm, 12 * mm, left)
            canvas.drawRightString(A4[0] - 18 * mm, 12 * mm, f"Page {doc.page}")
            canvas.restoreState()

        return draw_footer

    def _table(self, rows: list[list[str]]) -> Table:
        table = Table(rows, colWidths=None, repeatRows=1, hAlign="LEFT")
        style = TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F3A5F")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B8C4D0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF3F8")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
        table.setStyle(style)
        return table

    @staticmethod
    def _destination_name(trip: Trip) -> str:
        return trip.inputs.destination_id

    @staticmethod
    def _money(value) -> str:
        return format_pkr(value)

    @staticmethod
    def _stored_money(value) -> str:
        return money_to_string(value)
