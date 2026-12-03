"""Trip inputs, cost breakdown, and confirmed trip record."""

from dataclasses import dataclass
from decimal import Decimal
from typing import NamedTuple

from models.destination import DESTINATION_TYPES
from utils.errors import ValidationError
from utils.money import money_to_string, to_decimal
from utils.validators import (
    require_string,
    validate_choice,
    validate_integer,
    validate_positive_money,
)

WITHIN_BUDGET = "Within Budget"
EXACTLY_WITHIN_BUDGET = "Exactly Within Budget"
OVER_BUDGET = "Over Budget"
FEASIBILITY_STATUSES = (WITHIN_BUDGET, EXACTLY_WITHIN_BUDGET, OVER_BUDGET)


class CostBreakdown(NamedTuple):
    transportation: Decimal
    required_rooms: int
    accommodation: Decimal
    food: Decimal
    activities: Decimal
    miscellaneous: Decimal
    pre_emergency_subtotal: Decimal
    emergency_allowance: Decimal
    total: Decimal

    def to_dict(self) -> dict:
        return {
            "transportation": money_to_string(self.transportation),
            "required_rooms": self.required_rooms,
            "accommodation": money_to_string(self.accommodation),
            "food": money_to_string(self.food),
            "activities": money_to_string(self.activities),
            "miscellaneous": money_to_string(self.miscellaneous),
            "pre_emergency_subtotal": money_to_string(self.pre_emergency_subtotal),
            "emergency_allowance": money_to_string(self.emergency_allowance),
            "total": money_to_string(self.total),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CostBreakdown":
        if not isinstance(data, dict):
            raise ValidationError("Trip costs must be an object.", {"field": "costs"})
        return cls(
            transportation=to_decimal(data.get("transportation"), "transportation", nonnegative=True),
            required_rooms=validate_integer(
                data.get("required_rooms"), "required_rooms", min_value=1
            ),
            accommodation=to_decimal(data.get("accommodation"), "accommodation", nonnegative=True),
            food=to_decimal(data.get("food"), "food", nonnegative=True),
            activities=to_decimal(data.get("activities"), "activities", nonnegative=True),
            miscellaneous=to_decimal(
                data.get("miscellaneous"), "miscellaneous", nonnegative=True
            ),
            pre_emergency_subtotal=to_decimal(
                data.get("pre_emergency_subtotal"), "pre_emergency_subtotal", nonnegative=True
            ),
            emergency_allowance=to_decimal(
                data.get("emergency_allowance"), "emergency_allowance", nonnegative=True
            ),
            total=to_decimal(data.get("total"), "total", nonnegative=True),
        )


@dataclass(frozen=True)
class TripInputs:
    budget: Decimal
    travellers: int
    destination_id: str
    departure_city: str
    days: int
    nights: int
    travel_category: str
    transportation_preference: str
    accommodation_preference: str
    destination_type: str = "Any"

    @classmethod
    def from_dict(cls, data: dict, settings: dict) -> "TripInputs":
        if not isinstance(data, dict):
            raise ValidationError("Trip inputs must be an object.", {"field": "inputs"})
        limits = settings.get("trip_limits", {})
        min_travellers = validate_integer(
            limits.get("min_travellers", 1), "settings.min_travellers", min_value=1
        )
        max_travellers = validate_integer(
            limits.get("max_travellers", 50), "settings.max_travellers", min_value=min_travellers
        )
        min_days = validate_integer(limits.get("min_days", 1), "settings.min_days", min_value=1)
        max_days = validate_integer(
            limits.get("max_days", 30), "settings.max_days", min_value=min_days
        )

        travellers = validate_integer(
            data.get("travellers"), "travellers", min_value=min_travellers, max_value=max_travellers
        )
        days = validate_integer(data.get("days"), "days", min_value=min_days, max_value=max_days)
        nights = validate_integer(data.get("nights"), "nights", min_value=0, max_value=days)
        if nights > days:
            raise ValidationError("Nights cannot exceed days.", {"field": "nights"})
        destination_id = data.get("destination_id")
        destination_id = require_string(destination_id, "destination_id") if destination_id else ""
        return cls(
            budget=validate_positive_money(data.get("budget"), "budget"),
            travellers=travellers,
            destination_id=destination_id,
            departure_city=require_string(data.get("departure_city"), "departure_city"),
            days=days,
            nights=nights,
            travel_category=require_string(data.get("travel_category"), "travel_category"),
            transportation_preference=require_string(
                data.get("transportation_preference"), "transportation_preference"
            ),
            accommodation_preference=require_string(
                data.get("accommodation_preference"), "accommodation_preference"
            ),
            destination_type=validate_choice(
                data.get("destination_type", "Any"), DESTINATION_TYPES, "destination_type"
            ),
        )

    def to_dict(self) -> dict:
        return {
            "budget": money_to_string(self.budget),
            "travellers": self.travellers,
            "destination_id": self.destination_id,
            "departure_city": self.departure_city,
            "days": self.days,
            "nights": self.nights,
            "travel_category": self.travel_category,
            "transportation_preference": self.transportation_preference,
            "accommodation_preference": self.accommodation_preference,
            "destination_type": self.destination_type,
        }


def _validate_feasibility(data: dict) -> dict:
    if not isinstance(data, dict):
        raise ValidationError("Trip feasibility must be an object.", {"field": "feasibility"})
    status = validate_choice(data.get("status"), FEASIBILITY_STATUSES, "feasibility.status")
    return {
        "status": status,
        "cost_per_person": money_to_string(
            to_decimal(data.get("cost_per_person"), "cost_per_person", positive=True)
        ),
        "remaining_budget": money_to_string(
            to_decimal(data.get("remaining_budget"), "remaining_budget", nonnegative=True)
        ),
        "shortage": money_to_string(
            to_decimal(data.get("shortage"), "shortage", nonnegative=True)
        ),
    }


def normalize_itinerary_item(item: object, field: str) -> dict:
    if isinstance(item, str):
        return {"time": "", "text": require_string(item, field, max_length=500)}
    if not isinstance(item, dict):
        raise ValidationError(f"{field} must be a string or object.", {"field": field})
    time_value = item.get("time", item.get("at", ""))
    text_value = item.get("text", item.get("activity", item.get("label", item.get("description"))))
    time = "" if time_value in (None, "") else require_string(time_value, f"{field}.time", max_length=20)
    text = require_string(text_value, f"{field}.text", max_length=500)
    return {"time": time, "text": text}


def itinerary_item_text(item: object) -> str:
    normalized = normalize_itinerary_item(item, "itinerary.item")
    return f"{normalized['time']} {normalized['text']}".strip() if normalized["time"] else normalized["text"]


def _validate_itinerary(data: object, days: int) -> list[dict]:
    if not isinstance(data, list) or not data:
        raise ValidationError("Trip itinerary must be a non-empty list.", {"field": "itinerary"})
    seen = set()
    validated = []
    for index, entry in enumerate(data, start=1):
        if not isinstance(entry, dict):
            raise ValidationError(
                f"Itinerary day {index} must be an object.", {"field": f"itinerary[{index}]"}
            )
        day = validate_integer(
            entry.get("day"), f"itinerary[{index}].day", min_value=1, max_value=days
        )
        if day in seen:
            raise ValidationError(
                f"Duplicate itinerary day {day}.", {"field": f"itinerary[{index}].day"}
            )
        seen.add(day)
        title = require_string(
            entry.get("title"), f"itinerary[{index}].title", max_length=200
        )
        items = entry.get("items")
        if not isinstance(items, list) or not items:
            raise ValidationError(
                f"Itinerary day {day} must have items.", {"field": f"itinerary[{index}].items"}
            )
        normalized_items = [
            normalize_itinerary_item(item, f"itinerary[{day}].items[{item_index}]")
            for item_index, item in enumerate(items, start=1)
        ]
        validated.append({"day": day, "title": title, "items": normalized_items})
    if seen != set(range(1, days + 1)):
        raise ValidationError(
            "Trip itinerary must contain one entry for every day.", {"field": "itinerary"}
        )
    return validated


@dataclass
class Trip:
    id: str
    status: str
    inputs: TripInputs
    costs: CostBreakdown
    feasibility: dict
    itinerary: list
    revision: int = 1
    created_at: str = ""
    updated_at: str = ""
    source: str = ""
    demo_seed_id: str = ""

    @classmethod
    def from_dict(cls, data: dict, settings: dict) -> "Trip":
        if not isinstance(data, dict):
            raise ValidationError("Saved trip must be an object.", {"field": "trip"})
        status = validate_choice(data.get("status"), ("confirmed",), "trip.status")
        inputs = TripInputs.from_dict(data.get("inputs"), settings)
        itinerary = _validate_itinerary(data.get("itinerary"), inputs.days)
        source = data.get("source", "")
        demo_seed_id = data.get("demo_seed_id", "")
        source = "" if source in (None, "") else require_string(source, "trip.source", max_length=50)
        demo_seed_id = (
            ""
            if demo_seed_id in (None, "")
            else require_string(demo_seed_id, "trip.demo_seed_id", max_length=100)
        )
        return cls(
            id=require_string(data.get("id"), "trip.id", max_length=100),
            status=status,
            inputs=inputs,
            costs=CostBreakdown.from_dict(data.get("costs")),
            feasibility=_validate_feasibility(data.get("feasibility")),
            itinerary=itinerary,
            revision=validate_integer(data.get("revision", 1), "revision", min_value=1),
            created_at=require_string(data.get("created_at", ""), "created_at", max_length=100),
            updated_at=require_string(data.get("updated_at", ""), "updated_at", max_length=100),
            source=source,
            demo_seed_id=demo_seed_id,
        )

    def to_dict(self) -> dict:
        data = {
            "id": self.id,
            "revision": self.revision,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "inputs": self.inputs.to_dict(),
            "costs": self.costs.to_dict(),
            "feasibility": dict(self.feasibility),
            "itinerary": self.itinerary,
        }
        if self.source:
            data["source"] = self.source
        if self.demo_seed_id:
            data["demo_seed_id"] = self.demo_seed_id
        return data
