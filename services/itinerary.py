"""Destination-aware illustrative day-wise itinerary generation."""

from models.destination import Destination
from models.trip import TripInputs


class ItineraryGenerator:
    """Builds an itinerary from validated trip inputs and destination templates."""

    DISCLAIMER = "Illustrative itinerary only; verify timings, bookings, and local conditions."

    def generate(self, inputs: TripInputs, destination: Destination) -> list[dict]:
        templates = self._templates_for(destination)
        itinerary = []
        for day in range(1, inputs.days + 1):
            items = [{"time": "08:00", "text": self.DISCLAIMER}]
            kind = self._day_kind(day, inputs.days, inputs.nights)
            template = self._template_for_day(kind, day, templates)
            items.extend(self._activities_for_day(inputs, destination, day, kind, template))
            itinerary.append({"day": day, "title": self._title(day, inputs.days), "items": items})
        return itinerary

    def _templates_for(self, destination: Destination) -> dict[str, list[dict]]:
        grouped = {"arrival": [], "core": [], "departure": [], "same_day": [], "final": []}
        for template in getattr(destination, "itinerary_templates", ()) or ():
            kind = template.get("kind", "core")
            grouped.setdefault(kind, []).append(template)
        if not any(grouped.values()):
            sample = list(destination.sample_activities)
            grouped["same_day"] = [self._sample_template("same_day", "Same-day highlights", sample)]
            grouped["arrival"] = [self._sample_template("arrival", "Arrival and first look", sample)]
            grouped["core"] = [self._sample_template("core", "Local highlights", sample)]
            grouped["departure"] = [self._sample_template("departure", "Final highlights and return", sample)]
            grouped["final"] = grouped["departure"]
        for kind in ("arrival", "core", "departure", "same_day", "final"):
            if not grouped[kind] and grouped["core"]:
                grouped[kind] = grouped["core"]
        return grouped

    @staticmethod
    def _sample_template(kind: str, title_hint: str, sample: list[str]) -> dict:
        times = ["10:00", "13:00", "16:30", "19:30"]
        activities = []
        for index, activity in enumerate(sample[:4]):
            activities.append({"time": times[index % len(times)], "text": f"Visit {activity}."})
        if not activities:
            activities = [{"time": "10:00", "text": "Explore local highlights."}]
        return {"kind": kind, "title_hint": title_hint, "activities": tuple(activities)}

    @staticmethod
    def _day_kind(day: int, total_days: int, nights: int) -> str:
        if total_days == 1:
            return "same_day"
        if day == 1:
            return "arrival"
        if day == total_days:
            return "departure"
        if nights > 0 and day == nights and day < total_days:
            return "final"
        return "core"

    @staticmethod
    def _template_for_day(kind: str, day: int, templates: dict[str, list[dict]]) -> dict:
        options = templates.get(kind) or templates.get("core") or [{"kind": kind, "title_hint": kind.title(), "activities": ()}]
        return options[(day - 1) % len(options)]

    def _activities_for_day(
        self, inputs: TripInputs, destination: Destination, day: int, kind: str, template: dict
    ) -> list[dict]:
        items: list[dict] = []
        activities = [dict(item) for item in template.get("activities", ())]
        if kind == "same_day":
            items.append({"time": "08:30", "text": f"Depart from {inputs.departure_city}."})
            items.append(
                {
                    "time": "10:00",
                    "text": f"Arrive in {destination.name} by {inputs.transportation_preference.lower()} transport.",
                }
            )
            items.extend(self._timed_activities(activities, start="11:00"))
            items.append({"time": "18:30", "text": f"Begin return journey to {inputs.departure_city}."})
            return self._sorted_unique(items)

        if kind == "arrival":
            items.append({"time": "08:30", "text": f"Depart from {inputs.departure_city}."})
            items.append(
                {
                    "time": "12:30",
                    "text": f"Arrive in {destination.name} and check in with {inputs.accommodation_preference.lower()} arrangements as planned.",
                }
            )
            items.extend(self._timed_activities(activities, start="14:00"))
            if inputs.nights > 0:
                items.append(
                    {
                        "time": "20:30",
                        "text": f"Overnight stay in {destination.name} ({inputs.accommodation_preference} accommodation).",
                    }
                )
            return self._sorted_unique(items)

        if kind in {"departure", "final"}:
            items.extend(self._timed_activities(activities, start="09:00"))
            if inputs.nights > 0 and kind == "final":
                items.append(
                    {
                        "time": "20:30",
                        "text": f"Final night in {destination.name} ({inputs.accommodation_preference} accommodation).",
                    }
                )
            elif inputs.nights > 0 and day <= inputs.nights:
                items.append(
                    {
                        "time": "20:30",
                        "text": f"Overnight stay in {destination.name} ({inputs.accommodation_preference} accommodation).",
                    }
                )
            if day == inputs.days:
                items.append({"time": "17:30", "text": f"Return journey to {inputs.departure_city}."})
            return self._sorted_unique(items)

        items.append({"time": "09:00", "text": f"Start the day in {destination.name}."})
        items.extend(self._timed_activities(activities, start="10:00"))
        if inputs.nights > 0 and day <= inputs.nights:
            items.append(
                {
                    "time": "20:30",
                    "text": f"Overnight stay in {destination.name} ({inputs.accommodation_preference} accommodation).",
                }
            )
        if day == inputs.days:
            items.append({"time": "17:30", "text": f"Return journey to {inputs.departure_city}."})
        return self._sorted_unique(items)

    @staticmethod
    def _timed_activities(activities: list[dict], start: str = "10:00") -> list[dict]:
        if not activities:
            return []
        defaults = ["10:00", "13:00", "16:00", "19:00"]
        try:
            start_index = defaults.index(start)
        except ValueError:
            start_index = 0
        timed = []
        for index, activity in enumerate(activities):
            time = activity.get("time") or defaults[min(start_index + index, len(defaults) - 1)]
            timed.append({"time": str(time), "text": str(activity.get("text", "")).strip()})
        return timed

    @staticmethod
    def _sorted_unique(items: list[dict]) -> list[dict]:
        seen = set()
        cleaned = []
        for item in items:
            key = (item.get("time", ""), item.get("text", ""))
            if key in seen or not item.get("text"):
                continue
            seen.add(key)
            cleaned.append({"time": item.get("time", ""), "text": item.get("text", "")})
        return sorted(cleaned, key=lambda item: (item.get("time") == "", item.get("time", "")))

    @staticmethod
    def _title(day: int, total_days: int) -> str:
        if day == 1 and total_days == 1:
            return "Day 1 - Same-day trip"
        if day == 1:
            return "Day 1 - Departure and arrival"
        if day == total_days:
            return f"Day {day} - Final activities and return"
        return f"Day {day} - Sightseeing"
