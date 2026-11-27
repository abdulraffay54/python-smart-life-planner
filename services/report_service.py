"""Report orchestration with confirmation gates and safe file handling."""

import re
from pathlib import Path

from models.report import ReportMetadata
from utils.calculations import generate_id
from utils.errors import ConflictError, NotFoundError, PdfGenerationError, StoreError
from utils.money import money_to_string
from utils.time import compact_timestamp, utc_now_iso


class ReportService:
    def __init__(
        self,
        report_repository,
        trip_repository,
        budget_repository,
        developer_repository,
        pdf_generator,
        reports_dir: Path | str,
        destination_repository=None,
    ):
        self.destination_repository = destination_repository
        self.report_repository = report_repository
        self.trip_repository = trip_repository
        self.budget_repository = budget_repository
        self.developer_repository = developer_repository
        self.pdf_generator = pdf_generator
        self.reports_dir = Path(reports_dir)

    def generate_trip_report(self, trip_id: str) -> ReportMetadata:
        trip = self.trip_repository.get(trip_id)
        if trip is None:
            raise NotFoundError(f"Trip not found: {trip_id}")
        if trip.status != "confirmed":
            raise ConflictError("Only confirmed trips can generate reports.")
        destination_name = trip.inputs.destination_id
        if self.destination_repository is not None:
            destination = next(
                (
                    item
                    for item in self.destination_repository.load_all()
                    if item.id == trip.inputs.destination_id
                ),
                None,
            )
            if destination is not None:
                destination_name = destination.name
        summary = {
            "title": "Pakistan Trip Plan",
            "destination": destination_name,
            "destination_id": trip.inputs.destination_id,
            "total": money_to_string(trip.costs.total),
            "feasibility_status": trip.feasibility["status"],
        }
        return self._generate(
            "trip",
            trip_id,
            summary,
            lambda path, developer, report_id, generated_at: self.pdf_generator.generate_trip_pdf(
                path, trip, developer, report_id, generated_at, destination_name
            ),
        )

    def generate_budget_report(self, budget_id: str) -> ReportMetadata:
        budget = self.budget_repository.get(budget_id)
        if budget is None:
            raise NotFoundError(f"Budget not found: {budget_id}")
        if budget.status != "confirmed":
            raise ConflictError("Confirm the monthly budget before generating its report.")
        summary = budget.summary()
        return self._generate(
            "budget",
            budget_id,
            {
                "title": "Monthly Financial Report",
                "month": budget.month,
                "total_actual": summary["actual_total"],
                "savings": summary["savings"],
            },
            lambda path, developer, report_id, generated_at: self.pdf_generator.generate_budget_pdf(
                path, budget, developer, report_id, generated_at
            ),
        )

    def list_reports(self) -> list[dict]:
        reports = []
        for report in self.report_repository.list():
            item = report.to_dict()
            item["available"] = (self.reports_dir / report.filename).is_file()
            reports.append(item)
        return reports

    def get_report(self, report_id: str) -> ReportMetadata:
        report = self.report_repository.get(report_id)
        if report is None:
            raise NotFoundError(f"Report not found: {report_id}")
        return report

    def download_path(self, report_id: str) -> Path:
        report = self.get_report(report_id)
        path = (self.reports_dir / report.filename).resolve()
        base = self.reports_dir.resolve()
        if base not in path.parents:
            raise StoreError("Report path is outside the reports directory.")
        if not path.is_file():
            raise NotFoundError("The report file no longer exists.")
        return path

    def _generate(self, kind: str, source_id: str, summary: dict, builder) -> ReportMetadata:
        developer = self.developer_repository.load()
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        generated_at = utc_now_iso()
        safe_source = re.sub(r"[^A-Za-z0-9_-]", "_", source_id)[:40]
        for _ in range(10):
            report_id = generate_id("report")
            filename = f"{kind}_{safe_source}_{report_id}_{compact_timestamp()}.pdf"
            path = self.reports_dir / filename
            if not path.exists():
                break
        else:
            raise PdfGenerationError("Could not allocate a unique report filename.")
        try:
            builder(path, developer, report_id, generated_at)
        except Exception as exc:
            path.unlink(missing_ok=True)
            raise PdfGenerationError(f"PDF generation failed: {exc}") from exc
        report = ReportMetadata(
            id=report_id,
            type=kind,
            source_id=source_id,
            filename=filename,
            relative_path=f"reports/{filename}",
            generated_at=generated_at,
            developer_snapshot=developer.to_dict(),
            summary=summary,
        )
        try:
            self.report_repository.add(report)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return report
