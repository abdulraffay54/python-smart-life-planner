"""Trip cost calculation formula and boundary tests."""

from decimal import Decimal

import pytest

from models.trip import TripInputs
from services.trip_calculator import TripCostCalculator


def make_inputs(**overrides):
    payload = {
        "budget": "100000.00",
        "travellers": 3,
        "destination_id": "testville",
        "departure_city": "Lahore",
        "days": 2,
        "nights": 1,
        "travel_category": "Budget",
        "transportation_preference": "Public",
        "accommodation_preference": "Hostel",
        "destination_type": "Mountains",
    }
    payload.update(overrides)
    return payload


def test_full_cost_breakdown_matches_documented_formula(controlled_settings, controlled_destination):
    calculator = TripCostCalculator(controlled_settings)
    inputs = TripInputs.from_dict(make_inputs(), controlled_settings)
    costs = calculator.calculate(inputs, controlled_destination)
    assert costs.transportation == Decimal("3000.00")
    assert costs.required_rooms == 2
    assert costs.accommodation == Decimal("4000.00")
    assert costs.food == Decimal("3000.00")
    assert costs.activities == Decimal("100.00")
    assert costs.miscellaneous == Decimal("50.00")
    assert costs.pre_emergency_subtotal == Decimal("10150.00")
    assert costs.emergency_allowance == Decimal("1015.00")
    assert costs.total == Decimal("11165.00")


def test_zero_nights_produces_zero_accommodation(controlled_settings, controlled_destination):
    calculator = TripCostCalculator(controlled_settings)
    inputs = TripInputs.from_dict(make_inputs(nights=0), controlled_settings)
    costs = calculator.calculate(inputs, controlled_destination)
    assert costs.accommodation == Decimal("0.00")
    assert costs.total == Decimal("6765.00")


@pytest.mark.parametrize(
    "travellers,rooms", [(1, 1), (2, 1), (3, 2), (4, 2), (5, 3)]
)
def test_room_ceiling_boundaries(controlled_settings, controlled_destination, travellers, rooms):
    calculator = TripCostCalculator(controlled_settings)
    inputs = TripInputs.from_dict(make_inputs(travellers=travellers), controlled_settings)
    assert calculator.calculate(inputs, controlled_destination).required_rooms == rooms


def test_preference_multipliers_change_complete_cost(controlled_settings, controlled_destination):
    calculator = TripCostCalculator(controlled_settings)
    inputs = TripInputs.from_dict(
        make_inputs(
            travellers=2,
            nights=2,
            transportation_preference="Private",
            accommodation_preference="Hotel",
        ),
        controlled_settings,
    )
    costs = calculator.calculate(inputs, controlled_destination)
    assert costs.transportation == Decimal("4000.00")
    assert costs.accommodation == Decimal("8000.00")
    assert costs.total == Decimal("15565.00")


def test_emergency_allowance_uses_configured_percentage(controlled_settings, controlled_destination):
    controlled_settings["emergency_allowance"]["percent"] = "0.00"
    calculator = TripCostCalculator(controlled_settings)
    inputs = TripInputs.from_dict(make_inputs(), controlled_settings)
    costs = calculator.calculate(inputs, controlled_destination)
    assert costs.emergency_allowance == Decimal("0.00")
    assert costs.total == costs.pre_emergency_subtotal
