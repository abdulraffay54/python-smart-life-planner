"""Dynamic optimization, ranking, and no-solution tests."""

from decimal import Decimal

import pytest

from utils.money import to_decimal


@pytest.fixture
def over_budget_payload():
    return {
        "budget": "200000.00",
        "travellers": 6,
        "destination_id": "hunza",
        "departure_city": "Lahore",
        "days": 5,
        "nights": 4,
        "travel_category": "Standard",
        "transportation_preference": "Shared",
        "accommodation_preference": "Guesthouse",
        "destination_type": "Mountains",
    }


def test_optimizer_reports_budget_increase_and_feasible_alternatives(planner, over_budget_payload):
    result = planner.optimize_trip(over_budget_payload)
    assert result["over_budget"] is True
    increase = result["budget_increase"]
    assert to_decimal(increase["minimum_budget_required"]) > to_decimal(over_budget_payload["budget"])
    assert to_decimal(increase["additional_budget_needed"]) > 0
    assert result["alternatives"]
    for alternative in result["alternatives"]:
        assert to_decimal(alternative["costs"]["total"]) <= to_decimal(over_budget_payload["budget"])
        assert Decimal(alternative["costs"]["emergency_allowance"]) > 0


def test_ranking_prefers_preserved_destination_then_affordability(planner, over_budget_payload):
    result = planner.optimize_trip(over_budget_payload)
    first = result["alternatives"][0]
    assert first["destination"]["id"] == "hunza"
    assert first["changes"]


def test_all_optimization_axes_are_generated(planner, over_budget_payload):
    result = planner.optimize_trip(over_budget_payload)
    all_changes = [set(alt["changes"]) for alt in result["alternatives"]]
    assert any({"travellers"} & changes for changes in all_changes)
    assert any({"days", "nights"} & changes for changes in all_changes)
    assert any({"destination_id"} & changes for changes in all_changes)
    assert any(
        {"transportation_preference", "accommodation_preference", "travel_category"} & changes
        for changes in all_changes
    )


def test_maximum_feasible_travellers_does_not_exceed_original(planner, over_budget_payload):
    result = planner.optimize_trip(over_budget_payload)
    assert 1 <= result["maximum_feasible_travellers"] <= over_budget_payload["travellers"]


def test_no_feasible_alternatives_when_budget_is_too_small(planner, trip_payload):
    payload = {**trip_payload, "budget": "1.00"}
    result = planner.optimize_trip(payload)
    assert result["over_budget"] is True
    assert result["alternatives"] == []
    assert result["maximum_feasible_travellers"] is None
    assert any("increase" in message.lower() for message in result["messages"])


def test_emergency_allowance_is_included_in_every_feasible_alternative(planner, trip_payload):
    estimate = planner.estimate_trip(trip_payload)
    subtotal = to_decimal(estimate["costs"]["pre_emergency_subtotal"])
    payload = {**trip_payload, "budget": str(subtotal)}
    result = planner.optimize_trip(payload)
    assert result["current"]["feasibility"]["status"] == "Over Budget"
    for alternative in result["alternatives"]:
        total = to_decimal(alternative["costs"]["total"])
        assert total <= subtotal
        assert total > to_decimal(alternative["costs"]["pre_emergency_subtotal"])
