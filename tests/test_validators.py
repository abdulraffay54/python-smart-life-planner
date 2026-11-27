"""Validation and normalization boundary tests."""

import pytest

from models.trip import TripInputs
from utils.errors import ValidationError
from utils.money import format_pkr, to_decimal
from utils.validators import (
    normalize_name,
    validate_category_name,
    validate_date,
    validate_email,
    validate_integer,
    validate_month,
)


@pytest.mark.parametrize("value", ["", "abc", "-1", "0", None, True])
def test_budget_rejects_invalid_values(value):
    with pytest.raises(ValidationError):
        to_decimal(value, "budget", positive=True)


@pytest.mark.parametrize(
    "travellers,days,nights",
    [(0, 1, 0), (-1, 1, 0), ("abc", 1, 0), (2, 0, 0), (2, 3, 4), (2, 2, -1), (51, 2, 1)],
)
def test_trip_inputs_reject_invalid_counts(settings, travellers, days, nights):
    payload = {
        "budget": "10000.00",
        "travellers": travellers,
        "destination_id": "murree",
        "departure_city": "Lahore",
        "days": days,
        "nights": nights,
        "travel_category": "Standard",
        "transportation_preference": "Shared",
        "accommodation_preference": "Guesthouse",
        "destination_type": "Mountains",
    }
    with pytest.raises(ValidationError):
        TripInputs.from_dict(payload, settings)


def test_nights_equal_days_is_valid(settings):
    payload = {
        "budget": "10000.00",
        "travellers": 1,
        "destination_id": "murree",
        "departure_city": "Lahore",
        "days": 2,
        "nights": 2,
        "travel_category": "Standard",
        "transportation_preference": "Shared",
        "accommodation_preference": "Guesthouse",
        "destination_type": "Mountains",
    }
    assert TripInputs.from_dict(payload, settings).nights == 2


@pytest.mark.parametrize("value", ["2026-1", "2026-13", "11-2026", "abcd-01", "0000-01", ""])
def test_invalid_months_are_rejected(value):
    with pytest.raises(ValidationError):
        validate_month(value)


@pytest.mark.parametrize("value", ["not-an-email", "a@b", "", "a b@c.com"])
def test_invalid_emails_are_rejected(value):
    with pytest.raises(ValidationError):
        validate_email(value)


def test_category_names_are_normalized():
    assert normalize_name("  Emergency   Savings ") == "emergency savings"
    assert validate_category_name("  Grocery ")[1] == "grocery"


@pytest.mark.parametrize("value", ["2026-02-30", "not-a-date", ""])
def test_invalid_dates_are_rejected(value):
    with pytest.raises(ValidationError):
        validate_date(value)


def test_integer_validation_respects_bounds():
    assert validate_integer("5", "value", min_value=1, max_value=5) == 5
    with pytest.raises(ValidationError):
        validate_integer("6", "value", max_value=5)


def test_currency_formatting():
    assert format_pkr("1234.5") == "PKR 1,234.50"
