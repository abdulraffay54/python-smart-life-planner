"""ReportLab PDF, confirmation gate, and report-history boundary tests."""

import re
from pathlib import Path

import pytest

from models.developer import DeveloperProfile
from models.report import ReportMetadata
from models.trip import Trip
from pdf.pdf_generator import PDFReportGenerator
from utils.errors import ConflictError, NotFoundError, PdfGenerationError, ValidationError
from utils.money import format_pkr


def trip_model(planner, saved_trip: dict) -> Trip:
    return Trip.from_dict(saved_trip, planner.settings)


def developer_model(planner) -> DeveloperProfile:
    return DeveloperProfile.from_dict(planner.developer())


def page_count(raw: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page\b", raw))


def test_trip_pdf_contains_calculations_metadata_and_developer(
    planner, saved_trip, tmp_path
):
    trip = trip_model(planner, saved_trip)
    path = tmp_path / "trip.pdf"
    report_id = "report-test-001"
    generated_at = "2026-11-27T00:00:00Z"
    PDFReportGenerator().generate_trip_pdf(
        path, trip, developer_model(planner), report_id, generated_at
    )

    raw = path.read_bytes()
    assert raw.startswith(b"%PDF")
    for token in (
        "Smart Life Planner",
        "Pakistan Trip Plan",
        report_id,
        generated_at,
        trip.inputs.destination_id,
        trip.inputs.departure_city,
        trip.feasibility["status"],
        format_pkr(trip.costs.total),
        format_pkr(trip.costs.food),
        format_pkr(trip.inputs.budget),
        "Day 1",
    ):
        assert token.encode("utf-8") in raw, token


def test_trip_pdf_formats_all_money_fields_as_pkr(planner, saved_trip, tmp_path):
    trip = trip_model(planner, saved_trip)
    path = tmp_path / "formatted-trip.pdf"
    PDFReportGenerator().generate_trip_pdf(
        path, trip, developer_model(planner), "report-format", "2026-11-27T00:00:00Z"
    )
    raw = path.read_bytes()
    for value in (
        trip.feasibility["cost_per_person"],
        trip.feasibility["remaining_budget"],
        trip.feasibility["shortage"],
    ):
        assert format_pkr(value).encode("utf-8") in raw, value


def test_trip_report_pdf_uses_destination_display_name(planner, saved_trip):
    report = planner.generate_trip_report(saved_trip["id"])
    assert report["summary"]["destination"] == "Murree"
    assert report["summary"]["destination_id"] == "murree"
    raw = (planner.reports_dir / report["filename"]).read_bytes()
    assert b"Murree" in raw
    assert b"murree" not in raw


def test_budget_pdf_contains_summary_and_category_records(
    planner, saved_budget, tmp_path
):
    budget_id = saved_budget["id"]
    category = saved_budget["categories"][0]
    planner.add_expense(
        budget_id,
        {
            "category_id": category["id"],
            "description": "Weekly shopping",
            "amount": "7500.00",
            "date": "2026-11-03",
        },
    )
    budget_dict = planner.get_budget(budget_id)
    from models.budget import Budget

    budget = Budget.from_dict(budget_dict, planner.settings)
    path = tmp_path / "budget.pdf"
    PDFReportGenerator().generate_budget_pdf(
        path, budget, developer_model(planner), "report-budget-001", "2026-11-27T00:00:00Z"
    )

    raw = path.read_bytes()
    assert raw.startswith(b"%PDF")
    for token in (
        "Smart Life Planner",
        "Monthly Financial Report",
        "report-budget-001",
        budget.month,
        budget.type,
        category["name"],
        format_pkr(budget.available_amount),
        format_pkr("7500.00"),
        format_pkr(budget.summary()["savings"]),
        "Savings percentage",
    ):
        assert token.encode("utf-8") in raw, token


def test_footer_and_page_number_appear_on_every_page(planner, trip_payload, tmp_path):
    payload = {
        **trip_payload,
        "days": 30,
        "nights": 30,
        "budget": "1000000.00",
    }
    trip = trip_model(planner, planner.save_trip(payload))
    path = tmp_path / "long-trip.pdf"
    developer = developer_model(planner)
    PDFReportGenerator().generate_trip_pdf(
        path, trip, developer, "report-multipage", "2026-11-27T00:00:00Z"
    )

    raw = path.read_bytes()
    total_pages = page_count(raw)
    assert total_pages >= 2
    assert raw.count(f"GitHub: @{developer.github_username}".encode()) == total_pages
    assert raw.count(developer.email.encode()) == total_pages
    for number in range(1, total_pages + 1):
        assert f"Page {number}".encode() in raw


def test_footer_callback_draws_developer_profile_and_current_page(planner):
    class RecordingCanvas:
        def __init__(self):
            self.calls = []

        def saveState(self):
            self.calls.append(("saveState",))

        def restoreState(self):
            self.calls.append(("restoreState",))

        def setFont(self, *args):
            self.calls.append(("setFont", *args))

        def setFillColor(self, *args):
            self.calls.append(("setFillColor", *args))

        def drawString(self, *args):
            self.calls.append(("drawString", *args))

        def drawRightString(self, *args):
            self.calls.append(("drawRightString", *args))

    class RecordingDocument:
        page = 7

    developer = developer_model(planner)
    canvas = RecordingCanvas()
    callback = PDFReportGenerator()._footer_callback(developer)
    callback(canvas, RecordingDocument())

    texts = [call[3] for call in canvas.calls if call[0] == "drawString"]
    right_texts = [call[3] for call in canvas.calls if call[0] == "drawRightString"]
    assert developer.developer_name in texts[0]
    assert f"@{developer.github_username}" in texts[0]
    assert developer.email in texts[0]
    assert right_texts == ["Page 7"]
    assert canvas.calls[0][0] == "saveState"
    assert canvas.calls[-1][0] == "restoreState"


def test_unconfirmed_trip_cannot_generate_report(planner, saved_trip, monkeypatch):
    draft = trip_model(planner, saved_trip)
    draft.status = "draft"
    monkeypatch.setattr(
        planner.report_service.trip_repository, "get", lambda trip_id: draft
    )

    with pytest.raises(ConflictError):
        planner.generate_trip_report(saved_trip["id"])
    assert planner.list_reports() == []


def test_unconfirmed_budget_cannot_generate_report(planner, saved_budget):
    assert saved_budget["status"] == "draft"
    with pytest.raises(ConflictError):
        planner.generate_budget_report(saved_budget["id"])


def test_reports_receive_unique_filenames_and_are_not_overwritten(planner, saved_trip):
    first = planner.generate_trip_report(saved_trip["id"])
    second = planner.generate_trip_report(saved_trip["id"])

    assert first["id"] != second["id"]
    assert first["filename"] != second["filename"]
    for report in (first, second):
        assert (planner.reports_dir / report["filename"]).is_file()
    reports = planner.list_reports()
    assert len(reports) == 2
    assert all(item["available"] for item in reports)


def test_missing_reports_directory_is_created(planner, saved_trip):
    import shutil

    shutil.rmtree(planner.reports_dir)
    report = planner.generate_trip_report(saved_trip["id"])
    assert planner.reports_dir.is_dir()
    assert (planner.reports_dir / report["filename"]).is_file()


def test_pdf_failure_deletes_partial_file_and_skips_metadata(
    planner, saved_trip, monkeypatch
):
    def broken_generator(path: Path, *args, **kwargs):
        path.write_bytes(b"%PDF-1.4 partial")
        raise RuntimeError("printer unavailable")

    monkeypatch.setattr(
        planner.report_service.pdf_generator, "generate_trip_pdf", broken_generator
    )
    with pytest.raises(PdfGenerationError):
        planner.generate_trip_report(saved_trip["id"])
    assert list(planner.reports_dir.glob("*.pdf")) == []
    assert planner.list_reports() == []


def test_missing_report_file_is_reported_on_download(planner, saved_trip):
    report = planner.generate_trip_report(saved_trip["id"])
    (planner.reports_dir / report["filename"]).unlink()
    with pytest.raises(NotFoundError):
        planner.report_download_path(report["id"])


@pytest.mark.parametrize(
    "missing_field", ["id", "type", "source_id", "filename", "generated_at"]
)
def test_invalid_report_metadata_is_rejected(missing_field):
    payload = {
        "id": "report-1",
        "type": "trip",
        "source_id": "trip-1",
        "filename": "trip_1.pdf",
        "relative_path": "reports/trip_1.pdf",
        "generated_at": "2026-11-27T00:00:00Z",
        "developer_snapshot": {"developer_name": "A"},
        "summary": {"total": "100.00"},
    }
    del payload[missing_field]
    with pytest.raises(ValidationError):
        ReportMetadata.from_dict(payload)


@pytest.mark.parametrize(
    "field,value",
    [
        (
            "developer_snapshot",
            {"developer_name": "A", "github_username": "dev", "email": "not-an-email"},
        ),
        ("summary", {"total": "100.00"}),
    ],
)
def test_report_metadata_validates_developer_snapshot_and_summary(field, value):
    payload = {
        "id": "report-1",
        "type": "trip",
        "source_id": "trip-1",
        "filename": "trip_1.pdf",
        "relative_path": "reports/trip_1.pdf",
        "generated_at": "2026-11-27T00:00:00Z",
        "developer_snapshot": {
            "developer_name": "A",
            "github_username": "dev",
            "email": "dev@example.com",
        },
        "summary": {"title": "Pakistan Trip Plan", "total": "100.00"},
    }
    payload[field] = value
    with pytest.raises(ValidationError):
        ReportMetadata.from_dict(payload)
