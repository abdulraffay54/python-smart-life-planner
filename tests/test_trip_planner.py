"""Trip orchestration, persistence, and safe modification tests."""

import pytest

from utils.errors import NotFoundError, ValidationError


def test_estimate_does_not_persist(planner, trip_payload):
    estimate = planner.estimate_trip(trip_payload)
    assert estimate["costs"]["total"]
    assert planner.list_trips() == []


def test_confirmed_trip_is_persisted(planner, trip_payload):
    trip = planner.save_trip(trip_payload)
    assert trip["status"] == "confirmed"
    assert planner.get_trip(trip["id"])["id"] == trip["id"]
    assert len(planner.list_trips()) == 1


def test_unknown_destination_is_rejected(planner, trip_payload):
    payload = {**trip_payload, "destination_id": "atlantis"}
    with pytest.raises(ValidationError):
        planner.estimate_trip(payload)


def test_destination_type_can_select_a_destination(planner, trip_payload):
    payload = {**trip_payload, "destination_id": "", "destination_type": "Historical Places"}
    estimate = planner.estimate_trip(payload)
    assert estimate["destination"]["category"] == "Historical Places"


def test_mismatched_destination_type_is_rejected(planner, trip_payload):
    payload = {**trip_payload, "destination_type": "Historical Places"}
    with pytest.raises(ValidationError):
        planner.estimate_trip(payload)


def test_preview_edit_does_not_save_changes(planner, saved_trip):
    preview = planner.preview_trip_edit(saved_trip["id"], {"travellers": 2})
    assert preview["after"]["inputs"]["travellers"] == 2
    assert planner.get_trip(saved_trip["id"])["inputs"]["travellers"] == saved_trip["inputs"]["travellers"]


def test_cancelled_change_preserves_confirmed_trip(planner, saved_trip):
    planner.preview_trip_edit(saved_trip["id"], {"budget": "999999.00"})
    unchanged = planner.get_trip(saved_trip["id"])
    assert unchanged["inputs"]["budget"] == saved_trip["inputs"]["budget"]
    assert unchanged["revision"] == saved_trip["revision"]


def test_confirm_edit_persists_multiple_changes(planner, saved_trip):
    result = planner.confirm_trip_edit(
        saved_trip["id"],
        {
            "destination_id": "naran",
            "destination_type": "Lakes & Nature",
            "travellers": 2,
            "days": 2,
            "nights": 1,
        },
        True,
    )
    persisted = planner.get_trip(saved_trip["id"])
    assert persisted["inputs"]["destination_id"] == "naran"
    assert persisted["inputs"]["travellers"] == 2
    assert persisted["revision"] == saved_trip["revision"] + 1
    assert result["before"]["costs"]["total"] != result["after"]["costs"]["total"]


def test_confirmation_is_required_for_edits(planner, saved_trip):
    with pytest.raises(ValidationError):
        planner.confirm_trip_edit(saved_trip["id"], {"travellers": 2}, False)


def test_repeated_budget_changes_recalculate_feasibility(planner, saved_trip):
    first = planner.confirm_trip_edit(saved_trip["id"], {"budget": "1000.00"}, True)
    assert first["trip"]["feasibility"]["status"] == "Over Budget"
    second = planner.confirm_trip_edit(saved_trip["id"], {"budget": "1000000.00"}, True)
    assert second["trip"]["feasibility"]["status"] == "Within Budget"
    assert second["trip"]["revision"] == saved_trip["revision"] + 2


def test_delete_trip_and_missing_trip_errors(planner, saved_trip):
    planner.delete_trip(saved_trip["id"])
    with pytest.raises(NotFoundError):
        planner.get_trip(saved_trip["id"])
