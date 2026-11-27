"""Shared fixtures using isolated temporary data directories."""

import json
import shutil
from pathlib import Path

import pytest

from app import create_app
from models.destination import Destination
from services.smart_life_planner import SmartLifePlanner


@pytest.fixture
def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


@pytest.fixture
def isolated_root(tmp_path: Path, project_root: Path) -> Path:
    data = tmp_path / "data"
    config = tmp_path / "config"
    (tmp_path / "reports").mkdir()
    data.mkdir()
    config.mkdir()
    shutil.copy2(project_root / "data" / "destinations.json", data / "destinations.json")
    shutil.copy2(project_root / "config" / "app_settings.json", config / "app_settings.json")
    shutil.copy2(project_root / "config" / "developer.json", config / "developer.json")
    return tmp_path


@pytest.fixture
def planner(isolated_root: Path) -> SmartLifePlanner:
    return SmartLifePlanner.from_paths(isolated_root)


@pytest.fixture
def client(planner: SmartLifePlanner):
    return create_app(planner).test_client()


@pytest.fixture
def settings(project_root: Path) -> dict:
    return json.loads((project_root / "config" / "app_settings.json").read_text(encoding="utf-8"))


@pytest.fixture
def controlled_settings(settings: dict) -> dict:
    settings["emergency_allowance"] = {"percent": "10.00", "base": "pre_emergency_subtotal"}
    return settings


@pytest.fixture
def controlled_destination() -> Destination:
    return Destination.from_dict(
        {
            "id": "testville",
            "name": "Testville",
            "region": "Test Region",
            "category": "Mountains",
            "transportation_cost_per_person": "1000.00",
            "accommodation_cost_per_room_per_night": "2000.00",
            "food_cost_per_person_per_day": "500.00",
            "activities_cost_per_trip": "100.00",
            "miscellaneous_cost_per_trip": "50.00",
            "room_capacity": 2,
            "travel_options": {
                "Budget": {
                    "transport": {"Public": "1.00", "Private": "2.00"},
                    "accommodation": {"Hostel": "1.00", "Hotel": "2.00"},
                }
            },
            "sample_activities": ["Sample viewpoint", "Sample walk"],
            "itinerary_notes": "Illustrative only.",
        }
    )


@pytest.fixture
def trip_payload() -> dict:
    return {
        "budget": "50000.00",
        "travellers": 4,
        "destination_id": "murree",
        "departure_city": "Lahore",
        "days": 3,
        "nights": 2,
        "travel_category": "Standard",
        "transportation_preference": "Shared",
        "accommodation_preference": "Guesthouse",
        "destination_type": "Mountains",
    }


@pytest.fixture
def saved_trip(planner: SmartLifePlanner, trip_payload: dict) -> dict:
    return planner.save_trip(trip_payload)


@pytest.fixture
def saved_budget(planner: SmartLifePlanner) -> dict:
    return planner.create_budget(
        {
            "month": "2026-11",
            "type": "Home & Kitchen",
            "available_amount": "120000.00",
        }
    )
