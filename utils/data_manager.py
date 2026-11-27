"""JSON persistence layer with validation-on-load and atomic writes."""

import json
import os
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from models.budget import Budget
from models.developer import DeveloperProfile
from models.destination import Destination
from models.expense import Expense
from models.report import ReportMetadata
from models.trip import Trip
from utils.errors import (
    ConfigurationError,
    ConflictError,
    DataCorruptionError,
    NotFoundError,
    StoreError,
    ValidationError,
)
from utils.money import money_to_string

DEFAULT_DEVELOPER = {
    "developer_name": "Abdul Rafay",
    "github_username": "abdulraffay54",
    "email": "raffyabdul54@gmail.com",
}

DEFAULT_BUDGET_TYPES = {
    "Home & Kitchen": [
        {"name": "Grocery", "treat_as_savings": False},
        {"name": "Electricity", "treat_as_savings": False},
        {"name": "Gas", "treat_as_savings": False},
        {"name": "Water", "treat_as_savings": False},
        {"name": "Internet", "treat_as_savings": False},
        {"name": "Rent", "treat_as_savings": False},
        {"name": "Kitchen supplies", "treat_as_savings": False},
        {"name": "Medical expenses", "treat_as_savings": False},
        {"name": "Transportation", "treat_as_savings": False},
        {"name": "Emergency savings", "treat_as_savings": True},
        {"name": "Other expenses", "treat_as_savings": False},
    ],
    "Personal Finance": [
        {"name": "Cosmetics and personal care", "treat_as_savings": False},
        {"name": "Fitness and gym", "treat_as_savings": False},
        {"name": "Health and medical", "treat_as_savings": False},
        {"name": "Shopping", "treat_as_savings": False},
        {"name": "Clothing", "treat_as_savings": False},
        {"name": "Food and restaurants", "treat_as_savings": False},
        {"name": "Transportation", "treat_as_savings": False},
        {"name": "Education", "treat_as_savings": False},
        {"name": "Entertainment", "treat_as_savings": False},
        {"name": "Investments and savings", "treat_as_savings": True},
        {"name": "Other expenses", "treat_as_savings": False},
    ],
}

DEFAULT_SETTINGS = {
    "schema_version": 1,
    "currency": {"code": "PKR", "symbol": "PKR", "decimal_places": 2},
    "trip_limits": {
        "min_travellers": 1,
        "max_travellers": 50,
        "min_days": 1,
        "max_days": 30,
    },
    "emergency_allowance": {"percent": "10.00", "base": "pre_emergency_subtotal"},
    "web": {"host": "127.0.0.1", "port": 5000},
    "budget_types": DEFAULT_BUDGET_TYPES,
}


def _json_default(value: object) -> object:
    if isinstance(value, Decimal):
        return money_to_string(value)
    if hasattr(value, "to_dict"):
        return value.to_dict()
    raise TypeError(f"Cannot serialize {type(value).__name__} to JSON")


class JsonFileStore:
    """Read/write one JSON file safely."""

    def __init__(self, path: Path | str, default_factory, validator=None):
        self.path = Path(path)
        self._default_factory = default_factory
        self._validator = validator

    def load(self):
        if not self.path.exists():
            data = self._default_factory()
            self.save(data)
            return data
        try:
            text = self.path.read_text(encoding="utf-8")
        except OSError as exc:
            raise StoreError(f"Cannot read {self.path}: {exc}") from exc
        if not text.strip():
            raise DataCorruptionError(f"{self.path} is empty. Restore the file or delete it to reset.")
        try:
            data = json.loads(text, parse_float=Decimal)
        except json.JSONDecodeError as exc:
            raise DataCorruptionError(f"{self.path} contains invalid JSON: {exc.msg}") from exc
        if self._validator is not None:
            try:
                data = self._validator(data)
            except ValidationError as exc:
                raise DataCorruptionError(f"{self.path} contains invalid data: {exc.message}") from exc
        return data

    def save(self, data) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            serialized = json.dumps(data, default=_json_default, indent=2, ensure_ascii=False)
            temporary = self.path.parent / f".{self.path.name}.{uuid4().hex}.tmp"
            with temporary.open("x", encoding="utf-8") as handle:
                handle.write(serialized)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        except (OSError, TypeError) as exc:
            raise StoreError(f"Cannot save {self.path}: {exc}") from exc


def _collection_validator(key: str, schema_version: int = 1):
    def validate(data):
        if not isinstance(data, dict):
            raise ValidationError("Root JSON value must be an object.", {"field": "root"})
        if data.get("schema_version") != schema_version:
            raise ValidationError(
                f"Unsupported schema_version; expected {schema_version}.",
                {"field": "schema_version"},
            )
        records = data.get(key)
        if not isinstance(records, list):
            raise ValidationError(f"'{key}' must be a list.", {"field": key})
        return data

    return validate


def _parse_records(factory, raw_records: list, collection: str) -> list:
    """Convert model validation failures on load into corruption errors."""
    records = []
    for raw in raw_records:
        try:
            records.append(factory(raw))
        except ValidationError as exc:
            raise DataCorruptionError(
                f"Invalid {collection} record in JSON data: {exc.message}"
            ) from exc
    return records


class SettingsRepository:
    def __init__(self, path: Path | str):
        self.store = JsonFileStore(path, lambda: json.loads(json.dumps(DEFAULT_SETTINGS)))

    def load(self) -> dict:
        data = self.store.load()
        if not isinstance(data, dict):
            raise ConfigurationError("Application settings must be an object.")
        required = ("currency", "trip_limits", "emergency_allowance", "web", "budget_types")
        for key in required:
            if key not in data:
                raise ConfigurationError(f"Missing settings section: {key}.")
        return data


class DeveloperRepository:
    def __init__(self, path: Path | str):
        self.store = JsonFileStore(path, lambda: dict(DEFAULT_DEVELOPER))

    def load(self) -> DeveloperProfile:
        data = self.store.load()
        try:
            return DeveloperProfile.from_dict(data)
        except ValidationError as exc:
            raise ConfigurationError(f"Invalid developer configuration: {exc.message}") from exc

    def save(self, profile: DeveloperProfile) -> None:
        self.store.save(profile.to_dict())


class DestinationRepository:
    def __init__(self, path: Path | str):
        self.store = JsonFileStore(
            path,
            lambda: {
                "schema_version": 1,
                "cost_disclaimer": "Illustrative estimates only.",
                "destinations": [],
            },
            _collection_validator("destinations"),
        )

    def load_all(self) -> list[Destination]:
        data = self.store.load()
        destinations = []
        seen = set()
        for destination in _parse_records(
            Destination.from_dict, data["destinations"], "destination"
        ):
            if destination.id in seen:
                raise DataCorruptionError(f"Duplicate destination ID: {destination.id}")
            seen.add(destination.id)
            destinations.append(destination)
        return destinations

    def get(self, destination_id: str) -> Destination | None:
        return next((item for item in self.load_all() if item.id == destination_id), None)


class TripRepository:
    def __init__(self, path: Path | str, settings: dict):
        self.settings = settings
        self.store = JsonFileStore(
            path,
            lambda: {"schema_version": 1, "trips": []},
            _collection_validator("trips"),
        )

    def list(self) -> list[Trip]:
        data = self.store.load()
        trips = _parse_records(
            lambda raw: Trip.from_dict(raw, self.settings), data["trips"], "trip"
        )
        ids = [trip.id for trip in trips]
        if len(ids) != len(set(ids)):
            raise DataCorruptionError("Duplicate trip IDs found in data/trips.json.")
        return trips

    def get(self, trip_id: str) -> Trip | None:
        return next((trip for trip in self.list() if trip.id == trip_id), None)

    def add(self, trip: Trip) -> None:
        trips = self.list()
        if any(existing.id == trip.id for existing in trips):
            raise ConflictError(f"Trip ID already exists: {trip.id}")
        trips.append(trip)
        self._save(trips)

    def update(self, trip: Trip) -> None:
        trips = self.list()
        index = next((i for i, item in enumerate(trips) if item.id == trip.id), None)
        if index is None:
            raise NotFoundError(f"Trip not found: {trip.id}")
        trips[index] = trip
        self._save(trips)

    def delete(self, trip_id: str) -> None:
        trips = self.list()
        remaining = [trip for trip in trips if trip.id != trip_id]
        if len(remaining) == len(trips):
            raise NotFoundError(f"Trip not found: {trip_id}")
        self._save(remaining)

    def _save(self, trips: list[Trip]) -> None:
        self.store.save(
            {"schema_version": 1, "trips": [trip.to_dict() for trip in trips]}
        )


class BudgetRepository:
    def __init__(self, path: Path | str, settings: dict):
        self.settings = settings
        self.store = JsonFileStore(
            path,
            lambda: {"schema_version": 1, "budgets": []},
            _collection_validator("budgets"),
        )

    def list(self) -> list[Budget]:
        data = self.store.load()
        budgets = _parse_records(
            lambda raw: Budget.from_dict(raw, self.settings), data["budgets"], "budget"
        )
        budget_ids = [budget.id for budget in budgets]
        months = [budget.month for budget in budgets]
        expense_ids = [
            expense.id for budget in budgets for expense in budget.expenses
        ]
        if len(budget_ids) != len(set(budget_ids)):
            raise DataCorruptionError("Duplicate budget IDs found in data/budgets.json.")
        if len(months) != len(set(months)):
            raise DataCorruptionError("Duplicate budget months found in data/budgets.json.")
        if len(expense_ids) != len(set(expense_ids)):
            raise DataCorruptionError("Duplicate expense IDs found in data/budgets.json.")
        return budgets

    def get(self, budget_id: str) -> Budget | None:
        return next((budget for budget in self.list() if budget.id == budget_id), None)

    def get_by_month(self, month: str) -> Budget | None:
        return next((budget for budget in self.list() if budget.month == month), None)

    def add(self, budget: Budget) -> None:
        budgets = self.list()
        if any(existing.id == budget.id for existing in budgets):
            raise ConflictError(f"Budget ID already exists: {budget.id}")
        if any(existing.month == budget.month for existing in budgets):
            raise ConflictError(f"A budget for {budget.month} already exists.")
        self._ensure_unique_expense_ids(budgets + [budget])
        budgets.append(budget)
        self._save(budgets)

    def update(self, budget: Budget) -> None:
        budgets = self.list()
        index = next((i for i, item in enumerate(budgets) if item.id == budget.id), None)
        if index is None:
            raise NotFoundError(f"Budget not found: {budget.id}")
        if any(item.month == budget.month and item.id != budget.id for item in budgets):
            raise ConflictError(f"A budget for {budget.month} already exists.")
        budgets[index] = budget
        self._ensure_unique_expense_ids(budgets)
        self._save(budgets)

    def delete(self, budget_id: str) -> None:
        budgets = self.list()
        remaining = [budget for budget in budgets if budget.id != budget_id]
        if len(remaining) == len(budgets):
            raise NotFoundError(f"Budget not found: {budget_id}")
        self._save(remaining)

    @staticmethod
    def _ensure_unique_expense_ids(budgets: list[Budget]) -> None:
        ids = [expense.id for budget in budgets for expense in budget.expenses]
        if len(ids) != len(set(ids)):
            raise ConflictError("Expense IDs must be globally unique.")

    def _save(self, budgets: list[Budget]) -> None:
        self.store.save(
            {"schema_version": 1, "budgets": [budget.to_dict() for budget in budgets]}
        )


class ReportRepository:
    def __init__(self, path: Path | str):
        self.store = JsonFileStore(
            path,
            lambda: {"schema_version": 1, "reports": []},
            _collection_validator("reports"),
        )

    def list(self) -> list[ReportMetadata]:
        data = self.store.load()
        reports = _parse_records(ReportMetadata.from_dict, data["reports"], "report")
        ids = [report.id for report in reports]
        if len(ids) != len(set(ids)):
            raise DataCorruptionError("Duplicate report IDs found in data/reports.json.")
        return reports

    def add(self, report: ReportMetadata) -> None:
        reports = self.list()
        if any(item.id == report.id for item in reports):
            raise ConflictError(f"Report ID already exists: {report.id}")
        reports.append(report)
        self._save(reports)

    def get(self, report_id: str) -> ReportMetadata | None:
        return next((report for report in self.list() if report.id == report_id), None)

    def _save(self, reports: list[ReportMetadata]) -> None:
        self.store.save(
            {"schema_version": 1, "reports": [report.to_dict() for report in reports]}
        )
