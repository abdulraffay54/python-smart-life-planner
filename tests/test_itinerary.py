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


def text_items(day):
    parts = []
    for item in day["items"]:
        if isinstance(item, dict):
            parts.append(f"{item.get('time','')} {item.get('text','')}".strip())
        else:
            parts.append(str(item))
    return " ".join(parts)


def test_one_day_zero_night_itinerary(controlled_settings, controlled_destination):
    itinerary = ItineraryGenerator().generate(inputs(controlled_settings), controlled_destination)
    assert len(itinerary) == 1
    text = text_items(itinerary[0])
    assert "Depart from Lahore" in text
    assert "return journey" in text.lower()
    assert "Overnight" not in text
    assert "Illustrative itinerary only" in text


def test_multi_day_itinerary_includes_accommodation(controlled_settings, controlled_destination):
    itinerary = ItineraryGenerator().generate(
        inputs(controlled_settings, days=3, nights=2), controlled_destination
    )
    assert [day["day"] for day in itinerary] == [1, 2, 3]
    joined = " ".join(text_items(day) for day in itinerary)
    assert "Overnight" in joined or "Final night" in joined
    assert "return journey" in text_items(itinerary[2]).lower()


def test_short_trip_uses_destination_specific_activity(controlled_settings, controlled_destination):
    itinerary = ItineraryGenerator().generate(inputs(controlled_settings), controlled_destination)
    assert "Sample viewpoint" in text_items(itinerary[0])


def test_nights_equal_days_uses_final_night_then_checkout(
    controlled_settings, controlled_destination
):
    itinerary = ItineraryGenerator().generate(
        inputs(controlled_settings, days=2, nights=2), controlled_destination
    )
    first_day = text_items(itinerary[0])
    last_day = text_items(itinerary[1])
    assert "Final night in Testville" in last_day or "Overnight stay in Testville" in last_day
    assert "Return journey" in last_day
    assert "Illustrative itinerary only" in first_day
