"""Destination-aware illustrative day-wise itinerary generation."""

from models.destination import Destination
from models.trip import TripInputs


class ItineraryGenerator:
    """Builds an itinerary from validated trip inputs and destination samples."""

    def generate(self, inputs: TripInputs, destination: Destination) -> list[dict]:
        activities = list(destination.sample_activities)
        itinerary = []
        for day in range(1, inputs.days + 1):
            items = ["Illustrative itinerary only; verify timings, bookings, and local conditions."]
            if day == 1:
                items.append(f"Depart from {inputs.departure_city}.")
                items.append(
                    f"Travel to {destination.name} using {inputs.transportation_preference} transport."
                )
            else:
                items.append(f"Continue exploring {destination.name}.")

            activity = activities[(day - 1) % len(activities)]
            items.append(f"Sightseeing/activity: {activity}.")

            if inputs.nights > 0 and day <= inputs.nights:
                if day == inputs.days:
                    items.append(
                        f"Final night in {destination.name} "
                        f"({inputs.accommodation_preference} accommodation), then check out."
                    )
                else:
                    items.append(
                        f"Overnight stay in {destination.name} "
                        f"({inputs.accommodation_preference} accommodation)."
                    )
            if day == inputs.days:
                items.append(f"Return journey to {inputs.departure_city}.")
            itinerary.append(
                {
                    "day": day,
                    "title": self._title(day, inputs.days),
                    "items": items,
                }
            )
        return itinerary

    @staticmethod
    def _title(day: int, total_days: int) -> str:
        if day == 1 and total_days == 1:
            return "Day 1 - Same-day trip"
        if day == 1:
            return "Day 1 - Departure and arrival"
        if day == total_days:
            return f"Day {day} - Final activities and return"
        return f"Day {day} - Sightseeing"
