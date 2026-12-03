"""Destination catalogue model with data-driven travel preference options."""

from dataclasses import dataclass
from decimal import Decimal

from utils.errors import ValidationError
from utils.money import money_to_string, to_decimal
from utils.validators import require_string, validate_choice, validate_integer

TRAVEL_CATEGORIES = ("Budget", "Standard", "Premium")
DESTINATION_TYPES = ("Mountains", "Historical Places", "Lakes & Nature", "Any")
CATALOGUE_DESTINATION_TYPES = ("Mountains", "Historical Places", "Lakes & Nature")


@dataclass(frozen=True)
class Destination:
    id: str
    name: str
    region: str
    category: str
    transportation_cost_per_person: Decimal
    accommodation_cost_per_room_per_night: Decimal
    food_cost_per_person_per_day: Decimal
    activities_cost_per_trip: Decimal
    miscellaneous_cost_per_trip: Decimal
    room_capacity: int
    travel_options: dict
    sample_activities: tuple[str, ...]
    itinerary_notes: str = ""
    itinerary_templates: tuple[dict, ...] = ()

    @classmethod
    def from_dict(cls, data: dict) -> "Destination":
        if not isinstance(data, dict):
            raise ValidationError("Each destination must be an object.", {"field": "destination"})
        raw_options = data.get("travel_options")
        if not isinstance(raw_options, dict):
            raise ValidationError(
                "Destination travel_options must be an object.", {"field": "travel_options"}
            )
        activities = data.get("sample_activities", [])
        if not isinstance(activities, list) or not activities:
            raise ValidationError(
                "Destination sample_activities must be a non-empty list.",
                {"field": "sample_activities"},
            )
        templates = cls._validate_itinerary_templates(data.get("itinerary_templates", []))
        return cls(
            id=require_string(data.get("id"), "destination.id", max_length=100),
            name=require_string(data.get("name"), "destination.name"),
            region=require_string(data.get("region"), "destination.region"),
            category=validate_choice(
                data.get("category"), CATALOGUE_DESTINATION_TYPES, "destination.category"
            ),
            transportation_cost_per_person=to_decimal(
                data.get("transportation_cost_per_person"),
                "transportation_cost_per_person",
                positive=True,
            ),
            accommodation_cost_per_room_per_night=to_decimal(
                data.get("accommodation_cost_per_room_per_night"),
                "accommodation_cost_per_room_per_night",
                positive=True,
            ),
            food_cost_per_person_per_day=to_decimal(
                data.get("food_cost_per_person_per_day"),
                "food_cost_per_person_per_day",
                positive=True,
            ),
            activities_cost_per_trip=to_decimal(
                data.get("activities_cost_per_trip"), "activities_cost_per_trip", nonnegative=True
            ),
            miscellaneous_cost_per_trip=to_decimal(
                data.get("miscellaneous_cost_per_trip"),
                "miscellaneous_cost_per_trip",
                nonnegative=True,
            ),
            room_capacity=validate_integer(
                data.get("room_capacity"), "room_capacity", min_value=1, max_value=100
            ),
            travel_options=cls._validate_options(raw_options),
            sample_activities=tuple(
                require_string(activity, "sample activity", max_length=200)
                for activity in activities
            ),
            itinerary_notes=require_string(
                data.get("itinerary_notes", "Illustrative suggestions only."),
                "itinerary_notes",
                max_length=500,
            ),
            itinerary_templates=templates,
        )

    @staticmethod
    def _validate_itinerary_templates(raw_templates: object) -> tuple[dict, ...]:
        if raw_templates in (None, []):
            return ()
        if not isinstance(raw_templates, list):
            raise ValidationError(
                "Destination itinerary_templates must be a list.", {"field": "itinerary_templates"}
            )
        validated = []
        for index, template in enumerate(raw_templates, start=1):
            if not isinstance(template, dict):
                raise ValidationError(
                    f"itinerary_templates[{index}] must be an object.",
                    {"field": "itinerary_templates"},
                )
            kind = validate_choice(
                template.get("kind", "core"),
                ("arrival", "core", "departure", "same_day", "final"),
                f"itinerary_templates[{index}].kind",
            )
            title_hint = require_string(
                template.get("title_hint", kind.replace("_", " ").title()),
                f"itinerary_templates[{index}].title_hint",
                max_length=120,
            )
            activities = template.get("activities", [])
            if not isinstance(activities, list) or not activities:
                raise ValidationError(
                    f"itinerary_templates[{index}].activities must be a non-empty list.",
                    {"field": "itinerary_templates"},
                )
            normalized_activities = []
            for activity_index, activity in enumerate(activities, start=1):
                if not isinstance(activity, dict):
                    raise ValidationError(
                        f"itinerary_templates[{index}].activities[{activity_index}] must be an object.",
                        {"field": "itinerary_templates"},
                    )
                normalized_activities.append(
                    {
                        "time": require_string(
                            activity.get("time", ""), f"itinerary_templates[{index}].activities[{activity_index}].time", max_length=20
                        ),
                        "text": require_string(
                            activity.get("text", activity.get("activity", "")),
                            f"itinerary_templates[{index}].activities[{activity_index}].text",
                            max_length=200,
                        ),
                    }
                )
            validated.append({"kind": kind, "title_hint": title_hint, "activities": tuple(normalized_activities)})
        return tuple(validated)

    @staticmethod
    def _validate_options(raw_options: dict) -> dict:
        validated: dict[str, dict[str, dict[str, Decimal]]] = {}
        if not raw_options:
            raise ValidationError(
                "Destination must define travel options.", {"field": "travel_options"}
            )
        for raw_category, groups in raw_options.items():
            category = validate_choice(
                raw_category, TRAVEL_CATEGORIES, "travel_options.category"
            )
            if not isinstance(groups, dict):
                raise ValidationError(
                    "Travel option groups must be objects.", {"field": "travel_options"}
                )
            validated_groups: dict[str, dict[str, Decimal]] = {}
            for group_name in ("transport", "accommodation"):
                options = groups.get(group_name)
                if not isinstance(options, dict) or not options:
                    raise ValidationError(
                        f"travel_options.{category}.{group_name} must be a non-empty object.",
                        {"field": "travel_options"},
                    )
                validated_groups[group_name] = {
                    require_string(name, f"{group_name} option"): to_decimal(
                        value, f"{group_name} multiplier", positive=True
                    )
                    for name, value in options.items()
                }
            validated[category] = validated_groups
        return validated

    def validate_selection(
        self, travel_category: str, transportation: str, accommodation: str
    ) -> tuple[Decimal, Decimal]:
        category = validate_choice(
            travel_category, tuple(self.travel_options.keys()), "travel_category"
        )
        transport_options = self.travel_options[category]["transport"]
        accommodation_options = self.travel_options[category]["accommodation"]
        transport = validate_choice(transportation, tuple(transport_options), "transportation")
        lodging = validate_choice(accommodation, tuple(accommodation_options), "accommodation")
        return transport_options[transport], accommodation_options[lodging]

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "region": self.region,
            "category": self.category,
            "transportation_cost_per_person": money_to_string(
                self.transportation_cost_per_person
            ),
            "accommodation_cost_per_room_per_night": money_to_string(
                self.accommodation_cost_per_room_per_night
            ),
            "food_cost_per_person_per_day": money_to_string(self.food_cost_per_person_per_day),
            "activities_cost_per_trip": money_to_string(self.activities_cost_per_trip),
            "miscellaneous_cost_per_trip": money_to_string(self.miscellaneous_cost_per_trip),
            "room_capacity": self.room_capacity,
            "travel_options": {
                category: {
                    group: {
                        name: money_to_string(multiplier)
                        for name, multiplier in options.items()
                    }
                    for group, options in groups.items()
                }
                for category, groups in self.travel_options.items()
            },
            "sample_activities": list(self.sample_activities),
            "itinerary_notes": self.itinerary_notes,
            "itinerary_templates": [
                {
                    "kind": template["kind"],
                    "title_hint": template["title_hint"],
                    "activities": [dict(activity) for activity in template["activities"]],
                }
                for template in self.itinerary_templates
            ],
        }
