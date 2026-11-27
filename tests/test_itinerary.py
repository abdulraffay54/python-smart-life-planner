"""Day-wise itinerary generation tests."""

from models.trip import TripInputs
from services.itinerary import ItineraryGenerator


def inputs(settings, **overrides):
    payload = {
        "budget": "100000.00",
        "travellers": 2,
        "destination_id": "testville",
        "departure_city": "Lahore",
        "days": 1,
        "nights": 0,
        "travel_category": "Budget",
        "transportation_preference": "Public",
        "accommodation_preference": "Hostel",
        "destination_type": "Mountains",
    }
    payload.update(overrides)
    return TripInputs.from_dict(payload, settings)


def test_one_day_zero_night_itinerary(controlled_settings, controlled_destination):
    itinerary = ItineraryGenerator().generate(inputs(controlled_settings), controlled_destination)
    assert len(itinerary) == 1
    text = " ".join(itinerary[0]["items"])
    assert "Depart from Lahore" in text
    assert "Return journey to Lahore" in text
    assert "Overnight" not in text
    assert "Illustrative" in text


def test_multi_day_itinerary_includes_accommodation(controlled_settings, controlled_destination):
    itinerary = ItineraryGenerator().generate(
        inputs(controlled_settings, days=3, nights=2), controlled_destination
    )
    assert [day["day"] for day in itinerary] == [1, 2, 3]
    assert "Overnight" in " ".join(itinerary[0]["items"])
    assert "Overnight" in " ".join(itinerary[1]["items"])
    assert "Return journey" in " ".join(itinerary[2]["items"])


def test_short_trip_uses_destination_specific_activity(controlled_settings, controlled_destination):
    itinerary = ItineraryGenerator().generate(inputs(controlled_settings), controlled_destination)
    assert "Sample viewpoint" in " ".join(itinerary[0]["items"])


def test_nights_equal_days_uses_final_night_then_checkout(
    controlled_settings, controlled_destination
):
    itinerary = ItineraryGenerator().generate(
        inputs(controlled_settings, days=2, nights=2), controlled_destination
    )
    first_day = " ".join(itinerary[0]["items"])
    final_day = " ".join(itinerary[1]["items"])
    assert "Overnight stay in Testville (Hostel accommodation)." in first_day
    assert "Final night in Testville (Hostel accommodation), then check out." in final_day
    assert "Overnight stay" not in final_day
    assert "Return journey to Lahore" in final_day
