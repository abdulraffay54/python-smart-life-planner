"""Feasibility classification and exact-budget boundary tests."""

from decimal import Decimal

import pytest

from models.trip import EXACTLY_WITHIN_BUDGET, OVER_BUDGET, WITHIN_BUDGET
from models.trip import TripInputs
from services.feasibility_checker import TripFeasibilityChecker
from services.trip_calculator import TripCostCalculator


@pytest.mark.parametrize(
    "total,budget,status,remaining,shortage",
    [
        (Decimal("1000.00"), Decimal("1001.00"), WITHIN_BUDGET, "1.00", "0.00"),
        (Decimal("1000.00"), Decimal("1000.00"), EXACTLY_WITHIN_BUDGET, "0.00", "0.00"),
        (Decimal("1000.00"), Decimal("999.00"), OVER_BUDGET, "0.00", "1.00"),
    ],
)
def test_exact_budget_boundaries(total, budget, status, remaining, shortage):
    result = TripFeasibilityChecker.classify(total, budget, 2)
    assert result["status"] == status
    assert result["remaining_budget"] == remaining
    assert result["shortage"] == shortage
    assert result["cost_per_person"] == "500.00"


def test_insufficient_budget_for_one_traveller(controlled_settings, controlled_destination):
    calculator = TripCostCalculator(controlled_settings)
    inputs = TripInputs.from_dict(
        {
            "budget": "100.00",
            "travellers": 1,
            "destination_id": "testville",
            "departure_city": "Lahore",
            "days": 1,
            "nights": 0,
            "travel_category": "Budget",
            "transportation_preference": "Public",
            "accommodation_preference": "Hostel",
            "destination_type": "Mountains",
        },
        controlled_settings,
    )
    costs = calculator.calculate(inputs, controlled_destination)
    result = TripFeasibilityChecker.classify(costs.total, inputs.budget, inputs.travellers)
    assert result["status"] == OVER_BUDGET
    assert result["shortage"] == "1715.00"


def test_emergency_allowance_can_flip_feasibility(controlled_settings, controlled_destination):
    calculator = TripCostCalculator(controlled_settings)
    inputs = TripInputs.from_dict(
        {
            "budget": "1650.00",
            "travellers": 1,
            "destination_id": "testville",
            "departure_city": "Lahore",
            "days": 1,
            "nights": 0,
            "travel_category": "Budget",
            "transportation_preference": "Public",
            "accommodation_preference": "Hostel",
            "destination_type": "Mountains",
        },
        controlled_settings,
    )
    costs = calculator.calculate(inputs, controlled_destination)
    assert costs.pre_emergency_subtotal == Decimal("1650.00")
    assert TripFeasibilityChecker.classify(costs.pre_emergency_subtotal, inputs.budget, 1)["status"] == EXACTLY_WITHIN_BUDGET
    assert TripFeasibilityChecker.classify(costs.total, inputs.budget, 1)["status"] == OVER_BUDGET
