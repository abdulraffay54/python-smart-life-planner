"""Abstract report generator interface."""

from abc import ABC, abstractmethod
from pathlib import Path

from models.budget import Budget
from models.developer import DeveloperProfile
from models.trip import Trip


class ReportGenerator(ABC):
    @abstractmethod
    def generate_trip_pdf(
        self,
        path: Path,
        trip: Trip,
        developer: DeveloperProfile,
        report_id: str,
        generated_at: str,
        destination_name: str | None = None,
    ) -> None:
        """Write a confirmed trip PDF."""

    @abstractmethod
    def generate_budget_pdf(
        self,
        path: Path,
        budget: Budget,
        developer: DeveloperProfile,
        report_id: str,
        generated_at: str,
    ) -> None:
        """Write a confirmed monthly budget PDF."""
