"""Application facade shared by the CLI and Flask web API."""

import os
from pathlib import Path

from pdf.pdf_generator import PDFReportGenerator
from services.budget_manager import MonthlyBudgetManager
from services.report_service import ReportService
from services.trip_optimizer import TripOptimizer
from services.trip_planner import TripPlanner
from utils.calculations import RecentActivity
from utils.data_manager import (
    BudgetRepository,
    DeveloperRepository,
    DestinationRepository,
    ReportRepository,
    SettingsRepository,
    TripRepository,
)
from utils.time import current_month, utc_now_iso


class SmartLifePlanner:
    """Composes repositories and services for both front ends."""

    def __init__(self, settings: dict, data_dir: Path, config_dir: Path, reports_dir: Path, auto_seed_demo: bool = False):
        self.settings = settings
        self.data_dir = Path(data_dir)
        self.config_dir = Path(config_dir)
        self.reports_dir = Path(reports_dir)
        self.activity = RecentActivity()
        self.auto_seed_demo = auto_seed_demo

        self.destination_repository = DestinationRepository(self.data_dir / "destinations.json")
        self.trip_repository = TripRepository(self.data_dir / "trips.json", settings)
        self.budget_repository = BudgetRepository(self.data_dir / "budgets.json", settings)
        self.report_repository = ReportRepository(self.data_dir / "reports.json")
        self.developer_repository = DeveloperRepository(self.config_dir / "developer.json")

        self.trip_planner = TripPlanner(
            settings, self.trip_repository, self.destination_repository
        )
        self.trip_optimizer = TripOptimizer(self.trip_planner)
        self.budget_manager = MonthlyBudgetManager(settings, self.budget_repository)
        self.report_service = ReportService(
            self.report_repository,
            self.trip_repository,
            self.budget_repository,
            self.developer_repository,
            PDFReportGenerator(),
            self.reports_dir,
            self.destination_repository,
        )
        if self.auto_seed_demo:
            self._ensure_demo_data()

    @classmethod
    def from_paths(
        cls,
        base_dir: Path | str,
        data_dir: Path | str | None = None,
        config_dir: Path | str | None = None,
        reports_dir: Path | str | None = None,
        auto_seed_demo: bool = False,
    ) -> "SmartLifePlanner":
        base = Path(base_dir)
        data = Path(data_dir) if data_dir else base / "data"
        config = Path(config_dir) if config_dir else base / "config"
        reports = Path(reports_dir) if reports_dir else base / "reports"
        settings = SettingsRepository(config / "app_settings.json").load()
        return cls(settings, data, config, reports, auto_seed_demo=auto_seed_demo)

    @classmethod
    def from_environment(cls) -> "SmartLifePlanner":
        base = Path(__file__).resolve().parent.parent
        return cls.from_paths(
            base,
            data_dir=os.getenv("SLP_DATA_DIR"),
            config_dir=os.getenv("SLP_CONFIG_DIR"),
            reports_dir=os.getenv("SLP_REPORTS_DIR"),
            auto_seed_demo=os.getenv("SLP_DISABLE_DEMO_SEED") != "1",
        )

    def _ensure_demo_data(self) -> None:
        """Seed demo data for empty first-run workspaces; never overwrite user data."""
        try:
            budgets_path = self.data_dir / "budgets.json"
            trips_path = self.data_dir / "trips.json"
            marker_path = self.data_dir / "demo_seed.json"
            # Safety: only auto-seed when workspace has no budget/trip records and no opt-out marker.
            if marker_path.exists():
                return
            budgets_empty = not budgets_path.exists() or self._json_collection_empty(budgets_path, "budgets")
            trips_empty = not trips_path.exists() or self._json_collection_empty(trips_path, "trips")
            if not (budgets_empty and trips_empty):
                return
            from services.demo_seed import ensure_demo_data

            ensure_demo_data(self)
        except Exception:
            # Seeding must never block app startup.
            return

    @staticmethod
    def _json_collection_empty(path: Path, key: str) -> bool:
        try:
            import json

            data = json.loads(path.read_text(encoding="utf-8"))
            return isinstance(data, dict) and isinstance(data.get(key), list) and len(data.get(key)) == 0
        except Exception:
            return False

    def health(self) -> dict:
        return {"status": "ok", "application": "Smart Life Planner", "time": utc_now_iso()}

    def developer(self) -> dict:
        return self.developer_repository.load().to_dict()

    def destinations(self) -> dict:
        return self.trip_planner.list_destinations()

    def budget_types(self) -> dict:
        return {
            "types": list(self.settings.get("budget_types", {}).keys()),
            "categories": self.settings.get("budget_types", {}),
        }

    def estimate_trip(self, payload: dict) -> dict:
        estimate = self.trip_planner.build_estimate(payload)
        self.activity.add("Calculated a trip estimate.")
        return estimate

    def optimize_trip(self, payload: dict) -> dict:
        result = self.trip_optimizer.optimize(payload)
        self.activity.add("Calculated trip alternatives.")
        return result

    def save_trip(self, payload: dict) -> dict:
        trip = self.trip_planner.create_confirmed(payload)
        self.activity.add(f"Confirmed trip {trip.id}.")
        return trip.to_dict()

    def list_trips(self) -> list[dict]:
        return [trip.to_dict() for trip in self.trip_planner.list_trips()]

    def get_trip(self, trip_id: str) -> dict:
        return self.trip_planner.get_trip(trip_id).to_dict()

    def preview_trip_edit(self, trip_id: str, draft: dict) -> dict:
        return self.trip_planner.preview_edit(trip_id, draft)

    def confirm_trip_edit(self, trip_id: str, draft: dict, confirm: object) -> dict:
        result = self.trip_planner.confirm_edit(trip_id, draft, confirm)
        self.activity.add(f"Updated confirmed trip {trip_id}.")
        return result

    def delete_trip(self, trip_id: str) -> None:
        self.trip_planner.delete_trip(trip_id)
        self.activity.add(f"Deleted trip {trip_id}.")

    def list_budgets(self) -> list[dict]:
        return [budget.to_dict() for budget in self.budget_manager.list_budgets()]

    def get_budget(self, budget_id: str) -> dict:
        budget = self.budget_manager.get_budget(budget_id)
        return {**budget.to_dict(), "summary": budget.summary()}

    def create_budget(self, payload: dict) -> dict:
        budget = self.budget_manager.create_budget(payload)
        self.activity.add(f"Created budget for {budget.month}.")
        return budget.to_dict()

    def update_budget(self, budget_id: str, payload: dict) -> dict:
        budget = self.budget_manager.update_budget(budget_id, payload)
        self.activity.add(f"Updated budget {budget_id}.")
        return budget.to_dict()

    def confirm_budget(self, budget_id: str) -> dict:
        budget = self.budget_manager.confirm_budget(budget_id)
        self.activity.add(f"Confirmed budget {budget_id}.")
        return budget.to_dict()

    def delete_budget(self, budget_id: str) -> None:
        self.budget_manager.delete_budget(budget_id)
        self.activity.add(f"Deleted budget {budget_id}.")

    def add_category(self, budget_id: str, payload: dict) -> dict:
        return self.budget_manager.add_category(budget_id, payload).to_dict()

    def update_category(self, budget_id: str, category_id: str, payload: dict) -> dict:
        return self.budget_manager.update_category(budget_id, category_id, payload).to_dict()

    def delete_category(
        self, budget_id: str, category_id: str, reassign_to: str | None, archive: bool
    ) -> None:
        self.budget_manager.delete_category(
            budget_id, category_id, reassign_to=reassign_to, archive=archive
        )

    def add_expense(self, budget_id: str, payload: dict) -> dict:
        return self.budget_manager.add_expense(budget_id, payload).to_dict()

    def update_expense(self, budget_id: str, expense_id: str, payload: dict) -> dict:
        return self.budget_manager.update_expense(budget_id, expense_id, payload).to_dict()

    def delete_expense(self, budget_id: str, expense_id: str) -> None:
        self.budget_manager.delete_expense(budget_id, expense_id)

    def budget_summary(self, budget_id: str) -> dict:
        return self.budget_manager.get_summary(budget_id)

    def list_reports(self) -> list[dict]:
        return self.report_service.list_reports()

    def generate_trip_report(self, trip_id: str) -> dict:
        report = self.report_service.generate_trip_report(trip_id)
        self.activity.add(f"Generated trip report {report.id}.")
        return report.to_dict()

    def generate_budget_report(self, budget_id: str) -> dict:
        report = self.report_service.generate_budget_report(budget_id)
        self.activity.add(f"Generated budget report {report.id}.")
        return report.to_dict()

    def report_download_path(self, report_id: str) -> Path:
        return self.report_service.download_path(report_id)

    def dashboard(self) -> dict:
        trips = self.trip_planner.list_trips()
        budgets = self.budget_manager.list_budgets()
        month = current_month()
        current = next((budget for budget in budgets if budget.month == month), None)
        return {
            "saved_trip_count": len(trips),
            "saved_budget_count": len(budgets),
            "current_month": month,
            "current_budget": (
                {
                    "id": current.id,
                    "month": current.month,
                    "type": current.type,
                    "status": current.status,
                    **current.summary(),
                }
                if current
                else None
            ),
            "recent_activity": self.activity.items(),
            "developer": self.developer(),
        }
