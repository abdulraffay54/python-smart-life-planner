"""JSON persistence, validation-on-load, and safe-write tests."""

import json

import pytest

from utils.data_manager import (
    DestinationRepository,
    DeveloperRepository,
    JsonFileStore,
    TripRepository,
)
from utils.errors import DataCorruptionError


def test_missing_json_file_is_initialized(tmp_path):
    store = JsonFileStore(tmp_path / "nested" / "empty.json", lambda: {"items": []})
    assert store.load() == {"items": []}
    assert (tmp_path / "nested" / "empty.json").is_file()


@pytest.mark.parametrize("contents", ["", "{broken"])
def test_empty_or_malformed_json_raises_corruption_error(tmp_path, contents):
    path = tmp_path / "broken.json"
    path.write_text(contents, encoding="utf-8")
    store = JsonFileStore(path, lambda: {})
    with pytest.raises(DataCorruptionError):
        store.load()


def test_safe_write_round_trip_leaves_no_temporary_files(tmp_path):
    path = tmp_path / "roundtrip.json"
    store = JsonFileStore(path, lambda: {})
    store.save({"name": "murree", "amount": "12.30"})
    assert store.load() == {"name": "murree", "amount": "12.30"}
    assert not list(tmp_path.glob("*.tmp"))


def test_destination_repository_loads_sample_catalogue(isolated_root):
    destinations = DestinationRepository(isolated_root / "data" / "destinations.json").load_all()
    names = {destination.name for destination in destinations}
    assert {
        "Murree", "Nathiagali", "Swat", "Kalam", "Hunza", "Skardu", "Naran", "Lahore", "Islamabad"
    } <= names


def test_invalid_destination_record_is_rejected(tmp_path):
    path = tmp_path / "destinations.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "cost_disclaimer": "x",
                "destinations": [{"id": "bad", "name": "Bad"}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(DataCorruptionError):
        DestinationRepository(path).load_all()


def test_duplicate_trip_ids_are_rejected_on_load(planner, saved_trip, isolated_root):
    path = isolated_root / "data" / "trips.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["trips"].append(dict(raw["trips"][0]))
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(DataCorruptionError):
        TripRepository(path, planner.settings).list()


def test_invalid_developer_config_is_rejected(tmp_path):
    path = tmp_path / "developer.json"
    path.write_text(json.dumps({"developer_name": "A", "github_username": "", "email": "bad"}), encoding="utf-8")
    with pytest.raises(Exception):
        DeveloperRepository(path).load()
